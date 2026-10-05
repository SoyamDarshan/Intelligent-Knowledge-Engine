from langchain_community.embeddings import OllamaEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.core.config import settings


class VectorStoreService:
    def __init__(self):
        self.client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        # Using Ollama for embeddings for now to keep it local/free
        self.embeddings = OllamaEmbeddings(
            base_url=settings.OLLAMA_BASE_URL, model="nomic-embed-text"
        )

    def ensure_collection(self, collection: str | None = None):
        collection = collection or settings.QDRANT_COLLECTION
        collections = self.client.get_collections()
        exists = any(c.name == collection for c in collections.collections)
        if not exists:
            self.client.create_collection(
                collection_name=collection,
                vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE),
            )

    async def embed_and_store(self, text: str, meta: dict, collection: str | None = None):
        collection = collection or settings.QDRANT_COLLECTION
        import uuid

        self.ensure_collection(collection)
        vector = self.embeddings.embed_query(text)

        self.client.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=uuid.uuid4().hex, vector=vector, payload={"content": text, **meta}
                )
            ],
        )

    async def search(
        self,
        query: str,
        collection: str | None = None,
        limit: int = 5,
        score_threshold: float = 0.5,
    ):
        collection = collection or settings.QDRANT_COLLECTION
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
        collection = collection or settings.QDRANT_COLLECTION
        self.ensure_collection(collection)
        info = self.client.get_collection(collection)
        return {
            "collection": collection,
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status,
        }


vector_store = VectorStoreService()
