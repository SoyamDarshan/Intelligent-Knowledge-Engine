"""Document ingestion: load, chunk with the configured strategy, embed, store."""

import logging
import os
import uuid
from typing import Any

from langchain_community.document_loaders import PyPDFLoader, TextLoader

from app.core.settings import settings
from app.services.chunking import Chunk, Document, get_chunker
from app.services.vector_store import vector_store

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

logger = logging.getLogger(__name__)


def _payload(chunk: Chunk) -> dict[str, Any]:
    return {
        "source": chunk.source,
        "page": chunk.page,
        "section_id": chunk.section_id,
        "heading": chunk.heading,
        "chunk_index": chunk.chunk_index,
    }


def _point_id(chunk: Chunk) -> str:
    """The same chunk of the same source always gets the same id, so re-ingesting overwrites."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"{chunk.section_id}#{chunk.chunk_index}").hex


async def _store(documents: list[Document], collection: str | None) -> int:
    """Chunk and store the documents, then drop what earlier ingestions of the same sources left.

    New chunks are stored before the old ones are pruned. A chunk overwrites the old chunk with
    the same id, so a failure part-way leaves a mix of new and old chunks, never an empty
    source; running the ingestion again repairs it.
    """
    chunker = get_chunker(settings.chunking)
    kept: dict[str, list[str]] = {document.source: [] for document in documents}
    created = 0
    for document in documents:
        for chunk in chunker.chunk(document):
            point_id = _point_id(chunk)
            await vector_store.embed_and_store(
                text=chunk.text,
                meta=_payload(chunk),
                collection=collection,
                point_id=point_id,
            )
            kept[chunk.source].append(point_id)
            created += 1
    for source, point_ids in kept.items():
        await vector_store.delete_source_except(source, point_ids, collection)
    return created


async def ingest_documents(
    documents: list[dict[str, Any]], collection: str | None = None
) -> dict[str, Any]:
    """Ingest a list of documents into the vector store.

    Args:
        documents: List of dicts with 'content', 'source', and optional 'page'
        collection: Collection name; the configured default when omitted

    Returns:
        Dict with ingestion results
    """
    prepared = [
        Document(
            text=doc.get("content", ""),
            source=doc.get("source", "unknown"),
            page=doc.get("page", 0),
        )
        for doc in documents
    ]
    return {"status": "success", "chunks_created": await _store(prepared, collection)}


class IngestionService:
    async def process_file_path(self, file_path: str, filename: str) -> int:
        """Ingest an uploaded file and return the number of chunks stored (0 on failure)."""
        loader = PyPDFLoader(file_path) if filename.endswith(".pdf") else TextLoader(file_path)

        try:
            pages = loader.load()
            documents = [
                Document(
                    text=page.page_content,
                    source=filename,
                    page=page.metadata.get("page", 0),
                )
                for page in pages
            ]
            return await _store(documents, None)
        except (OSError, ValueError, RuntimeError) as e:
            logger.error("Error processing %s: %s", filename, e)
            return 0


ingestion_service = IngestionService()
