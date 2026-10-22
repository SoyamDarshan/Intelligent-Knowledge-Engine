"""Characterization tests: what ingestion does today, before any refactor.

These pin the current behaviour so the chunking and settings work can be shown
not to change it. They use a fake vector store, so no Qdrant or Ollama is needed.
"""

import pytest
from langchain_core.documents import Document

from app.services import ingestion as ingestion_module
from app.services.ingestion import ingest_documents, ingestion_service
from app.services.knowledge_service import knowledge_service

UPLOAD_CHUNK_LIMIT = 4000  # LangChain's default recursive splitter size


class FakeVectorStore:
    """Records what would have been embedded and stored."""

    def __init__(self):
        self.stored = []

    async def embed_and_store(self, text, meta, collection=None):
        self.stored.append({"text": text, "meta": meta, "collection": collection})


@pytest.fixture
def store(monkeypatch):
    fake = FakeVectorStore()
    monkeypatch.setattr(ingestion_module, "vector_store", fake)
    return fake


class TestUploadPath:
    """IngestionService.process_file_path: the path the /api/ingest endpoint uses."""

    @pytest.mark.asyncio
    async def test_short_text_is_one_chunk_with_source_and_page(self, store, tmp_path):
        path = tmp_path / "note.txt"
        path.write_text("short note", encoding="utf-8")

        count = await ingestion_service.process_file_path(str(path), "note.txt")

        assert count == 1
        assert store.stored == [
            {"text": "short note", "meta": {"source": "note.txt", "page": 0}, "collection": None}
        ]

    @pytest.mark.asyncio
    async def test_long_text_is_split_into_bounded_chunks(self, store, tmp_path):
        text = "alpha beta gamma delta epsilon. " * 300  # 9,600 characters
        path = tmp_path / "long.txt"
        path.write_text(text, encoding="utf-8")

        count = await ingestion_service.process_file_path(str(path), "long.txt")

        assert count == 3
        assert [len(s["text"]) <= UPLOAD_CHUNK_LIMIT for s in store.stored] == [True] * 3
        assert {s["meta"]["source"] for s in store.stored} == {"long.txt"}
        assert {s["meta"]["page"] for s in store.stored} == {0}

    @pytest.mark.asyncio
    async def test_pdf_filename_uses_the_pdf_loader_and_keeps_page_numbers(
        self, store, tmp_path, monkeypatch
    ):
        class FakePdfLoader:
            def __init__(self, file_path):
                self.file_path = file_path

            def load_and_split(self):
                return [
                    Document(page_content="first page", metadata={"page": 0}),
                    Document(page_content="second page", metadata={"page": 1}),
                ]

        monkeypatch.setattr(ingestion_module, "PyPDFLoader", FakePdfLoader)

        count = await ingestion_service.process_file_path(str(tmp_path / "a.pdf"), "a.pdf")

        assert count == 2
        assert [(s["text"], s["meta"]) for s in store.stored] == [
            ("first page", {"source": "a.pdf", "page": 0}),
            ("second page", {"source": "a.pdf", "page": 1}),
        ]

    @pytest.mark.asyncio
    async def test_unreadable_file_returns_zero_and_stores_nothing(self, store, tmp_path):
        count = await ingestion_service.process_file_path(
            str(tmp_path / "missing.txt"), "missing.txt"
        )

        assert count == 0
        assert store.stored == []


class TestDocumentListPath:
    """ingest_documents: fixed 1,000-character slices, used by KnowledgeService."""

    @pytest.mark.asyncio
    async def test_2500_characters_become_1000_1000_500(self, store):
        result = await ingest_documents([{"content": "x" * 2500, "source": "a.md", "page": 3}])

        assert result == {"status": "success", "chunks_created": 3}
        assert [len(s["text"]) for s in store.stored] == [1000, 1000, 500]
        assert "".join(s["text"] for s in store.stored) == "x" * 2500
        assert all(s["meta"] == {"source": "a.md", "page": 3} for s in store.stored)

    @pytest.mark.asyncio
    async def test_missing_source_and_page_get_defaults(self, store):
        await ingest_documents([{"content": "hello"}])

        assert store.stored[0]["meta"] == {"source": "unknown", "page": 0}

    @pytest.mark.asyncio
    async def test_empty_content_creates_no_chunks(self, store):
        result = await ingest_documents([{"content": "", "source": "empty.txt"}])

        assert result == {"status": "success", "chunks_created": 0}
        assert store.stored == []

    @pytest.mark.asyncio
    async def test_collection_name_is_passed_through(self, store):
        await ingest_documents([{"content": "hello"}], collection="notes")

        assert store.stored[0]["collection"] == "notes"

    @pytest.mark.asyncio
    async def test_knowledge_service_reports_documents_and_chunks(self, store):
        docs = [{"content": "a" * 1500, "source": "one"}, {"content": "b", "source": "two"}]

        result = await knowledge_service.ingest(docs)

        assert result == {"status": "success", "documents_processed": 2, "chunks_created": 3}
