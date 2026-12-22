"""Embeddings from Ollama and the book collection in Qdrant. Points carry no text."""

import time  # noqa: I001 baseline
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.core.settings.books import BooksSettings
from app.services.bookstore.errors import StoreUnavailable

# The task formats each model was trained with: (document, query).
_FORMATS = {
    "embeddinggemma": ("title: {title} | text: {text}", "task: search result | query: "),
    "nomic-embed-text": ("search_document: {title}\n{text}", "search_query: "),
}
_PLAIN = ("{title}\n{text}", "")
_RETRY_WAITS = (15, 30, 60, 120)  # seconds


@contextmanager
def _reach(what: str) -> Iterator[None]:
    try:
        yield
    except StoreUnavailable:
        raise
    except Exception as error:  # the clients raise many unrelated types when a service is down
        raise StoreUnavailable(f"{what}: {error}") from error


def _books_filter(book_ids: list[int]) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key="book_id", match=models.MatchAny(any=book_ids))]
    )


class VectorIndex:
    def __init__(self, config: BooksSettings) -> None:
        self._config = config
        self.model = config.embedding_model
        self._document, self._query = _FORMATS.get(self.model.split(":")[0], _PLAIN)
        self._client = QdrantClient(url=config.qdrant_url, timeout=60)
        self._http = httpx.Client(base_url=config.ollama_url, timeout=600)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        with _reach(f"embedding with {self.model} at {self._config.ollama_url}"):
            body = {"model": self.model, "input": texts, "truncate": False}
            for wait in _RETRY_WAITS:
                response = self._http.post("/api/embed", json=body)
                # A long load can use up Windows' sockets inside Ollama; they free in minutes.
                if response.status_code == 200 or "dial tcp" not in response.text:
                    break
                time.sleep(wait)
            else:
                response = self._http.post("/api/embed", json=body)
            if response.status_code != 200:
                raise StoreUnavailable(f"Ollama: {response.text.strip()}")
            embeddings: list[list[float]] = response.json()["embeddings"]
            return embeddings

    def exists(self) -> bool:
        with _reach(f"Qdrant at {self._config.qdrant_url}"):
            found = self._client.get_collections().collections
            return any(c.name == self._config.collection for c in found)

    def ensure(self) -> None:
        if not self.exists():
            with _reach("creating the Qdrant collection"):
                self._client.create_collection(
                    collection_name=self._config.collection,
                    vectors_config=models.VectorParams(
                        size=self._config.embedding_dimension, distance=models.Distance.COSINE
                    ),
                )
        with _reach("setting the Qdrant clean-up threshold"):
            # By default deleted vectors stay on disk until a fifth of a segment is deleted.
            self._client.update_collection(
                collection_name=self._config.collection,
                optimizer_config=models.OptimizersConfigDiff(
                    deleted_threshold=0.001, vacuum_min_vector_number=100
                ),
            )

    def embed(self, title: str, texts: list[str]) -> list[list[float]]:
        size = self._config.batch_size
        vectors: list[list[float]] = []
        for start in range(0, len(texts), size):
            batch = texts[start : start + size]
            vectors += self._embed([self._document.format(title=title, text=t) for t in batch])
        return vectors

    def add(self, book_id: int, ids: list[int], vectors: list[list[float]]) -> None:
        size = self._config.batch_size * 8
        for start in range(0, len(ids), size):
            with _reach("storing vectors in Qdrant"):
                self._client.upsert(
                    collection_name=self._config.collection,
                    points=[
                        models.PointStruct(id=i, vector=v, payload={"book_id": book_id})
                        for i, v in zip(
                            ids[start : start + size], vectors[start : start + size], strict=True
                        )
                    ],
                )

    def delete_points(self, ids: list[int]) -> None:
        with _reach("deleting from Qdrant"):
            self._client.delete(
                collection_name=self._config.collection,
                points_selector=models.PointIdsList(points=[*ids]),
            )

    def delete_book(self, book_id: int) -> None:
        with _reach("deleting from Qdrant"):
            self._client.delete(
                collection_name=self._config.collection,
                points_selector=models.FilterSelector(filter=_books_filter([book_id])),
            )

    def count(self, book_id: int) -> int:
        with _reach("counting in Qdrant"):
            return self._client.count(
                collection_name=self._config.collection,
                count_filter=_books_filter([book_id]),
                exact=True,
            ).count

    def search(self, query: str, limit: int, book_ids: list[int] | None) -> list[tuple[int, float]]:
        vector = self._embed([self._query + query])[0]
        with _reach("searching Qdrant"):
            hits = self._client.search(
                collection_name=self._config.collection,
                query_vector=vector,
                limit=limit,
                query_filter=None if book_ids is None else _books_filter(book_ids),
                score_threshold=self._config.min_similarity or None,
            )
        return [(int(hit.id), hit.score) for hit in hits]
