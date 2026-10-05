import os
from typing import Any

from app.services.vector_store import vector_store
from langchain_community.document_loaders import PyPDFLoader, TextLoader

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


async def ingest_documents(
    documents: list[dict[str, Any]],
    collection: str = "documents"
) -> dict[str, Any]:
    """Ingest a list of documents into the vector store.
    
    Args:
        documents: List of dicts with 'content', 'source', and optional 'page'
        collection: Collection name
    
    Returns:
        Dict with ingestion results
    """
    chunks_created = 0
    
    for doc in documents:
        content = doc.get("content", "")
        source = doc.get("source", "unknown")
        page = doc.get("page", 0)
        
        # Simple chunking - in production use proper text splitter
        chunk_size = 1000
        chunks = [content[i:i+chunk_size] for i in range(0, len(content), chunk_size)]
        
        for chunk in chunks:
            await vector_store.embed_and_store(
                text=chunk,
                meta={"source": source, "page": page},
                collection=collection
            )
            chunks_created += 1
    
    return {
        "status": "success",
        "chunks_created": chunks_created
    }


class IngestionService:
    async def process_file_path(self, file_path: str, filename: str):
        # Determine loader
        if filename.endswith(".pdf"):
            loader = PyPDFLoader(file_path)
        else:
            loader = TextLoader(file_path)
            
        # Load and split
        try:
            pages = loader.load_and_split()
            
            # Embed and store
            for page in pages:
                await vector_store.embed_and_store(
                    text=page.page_content,
                    meta={"source": filename, "page": page.metadata.get("page", 0)}
                )
            return len(pages)
        except (OSError, ValueError, RuntimeError) as e:
            print(f"Error processing {filename}: {e}")
            return 0


ingestion_service = IngestionService()
