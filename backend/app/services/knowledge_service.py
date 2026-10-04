"""Knowledge service for document ingestion and retrieval."""
from typing import List, Dict, Any, Optional
from app.services.ingestion import ingest_documents
from app.services.vector_store import vector_store


class KnowledgeService:
    """High-level service for knowledge management."""
    
    async def ingest(
        self,
        documents: List[Dict[str, Any]],
        collection: str = "documents"
    ) -> Dict[str, Any]:
        """Ingest documents into the knowledge base."""
        result = await ingest_documents(documents, collection)
        return {
            "status": "success",
            "documents_processed": len(documents),
            "chunks_created": result.get("chunks_created", 0),
        }
    
    async def search(
        self,
        query: str,
        collection: str = "documents",
        limit: int = 5,
        score_threshold: float = 0.5
    ) -> List[Dict[str, Any]]:
        """Search the knowledge base."""
        results = await vector_store.search(
            query, 
            collection=collection,
            limit=limit,
            score_threshold=score_threshold
        )
        return results
    
    async def get_stats(self, collection: str = "documents") -> Dict[str, Any]:
        """Get collection statistics."""
        return await vector_store.get_collection_stats(collection)


knowledge_service = KnowledgeService()
