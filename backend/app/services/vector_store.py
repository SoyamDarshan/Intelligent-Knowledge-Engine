from langchain_community.embeddings import OllamaEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.core.settings import settings


class VectorStoreService:
    def __init__(self):
        self.client = QdrantClient(host=settings.vector_store.host, port=settings.vector_store.port)
        # Using Ollama for embeddings for now to keep it local/free
        self.embeddings = OllamaEmbeddings(
            base_url=settings.llm.ollama_base_url, model=settings.embeddings.model
        )

    def ensure_collection(self, collection: str | None = None):
        collection = collection or settings.vector_store.collection
        collections = self.client.get_collections()
        exists = any(c.name == collection for c in collections.collections)
        if not exists:
            self.client.create_collection(
                collection_name=collection,
                vectors_config=models.VectorParams(
                    size=settings.embeddings.dimension, distance=models.Distance.COSINE
                ),
            )

    async def embed_and_store(
        self,
        text: str,
        meta: dict,
        collection: str | None = None,
        point_id: str | None = None,
    ):
        """Embed ``text`` and store it. A given ``point_id`` replaces any point already using it."""
        collection = collection or settings.vector_store.collection
        import uuid

        self.ensure_collection(collection)
        vector = self.embeddings.embed_query(text)

        self.client.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=point_id or uuid.uuid4().hex,
                    vector=vector,
                    payload={"content": text, **meta},
                )
            ],
        )

    async def delete_source_except(
        self, source: str, keep_ids: list[str], collection: str | None = None
    ) -> None:
        """Delete every point of ``source`` whose id is not in ``keep_ids``.

        Used after re-ingesting a source: its fresh chunks are stored first, then whatever an
        earlier ingestion left behind is removed, so a failure never leaves the source empty.
        """
        collection = collection or settings.vector_store.collection
        self.ensure_collection(collection)
        stale = models.Filter(
            must=[models.FieldCondition(key="source", match=models.MatchValue(value=source))],
            must_not=[models.HasIdCondition(has_id=list(keep_ids))] if keep_ids else None,
        )
        self.client.delete(
            collection_name=collection, points_selector=models.FilterSelector(filter=stale)
        )

    async def search(
        self,
        query: str,
        collection: str | None = None,
        limit: int | None = None,
        score_threshold: float | None = None,
    ):
        collection = collection or settings.vector_store.collection
        limit = settings.retrieval.limit if limit is None else limit
        if score_threshold is None:
            score_threshold = settings.retrieval.score_threshold
        self.ensure_collection(collection)
        query_vector = self.embeddings.embed_query(query)
        hits = self.client.search(
            collection_name=collection,
            query_vector=query_vector,
            limit=limit,
            score_threshold=score_threshold,
        )
        return [
            {"content": hit.payload["content"], "score": hit.score, "meta": hit.payload}
            for hit in hits
        ]

    async def get_collection_stats(self, collection: str | None = None) -> dict:
        collection = collection or settings.vector_store.collection
        self.ensure_collection(collection)
        info = self.client.get_collection(collection)
        return {
            "collection": collection,
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status,
        }


vector_store = VectorStoreService()
