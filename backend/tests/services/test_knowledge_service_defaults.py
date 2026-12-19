"""KnowledgeService leaves the collection to the settings unless one is given."""

import pytest

from app.services import knowledge_service as knowledge_module


@pytest.fixture
def recorded(monkeypatch):
    calls = {}

    async def fake_ingest(documents, collection=None):
        calls["ingest"] = collection
        return {"status": "success", "chunks_created": 0}

    class FakeStore:
        async def get_collection_stats(self, collection=None):
            calls["stats"] = collection
            return {}

    monkeypatch.setattr(knowledge_module, "ingest_documents", fake_ingest)
    monkeypatch.setattr(knowledge_module, "vector_store", FakeStore())
    return calls


@pytest.mark.asyncio
async def test_ingest_without_a_collection_passes_none(recorded):
    await knowledge_module.knowledge_service.ingest([])

    assert recorded["ingest"] is None


@pytest.mark.asyncio
async def test_stats_without_a_collection_passes_none(recorded):
    await knowledge_module.knowledge_service.get_stats()

    assert recorded["stats"] is None


@pytest.mark.asyncio
async def test_an_explicit_collection_is_passed_through(recorded):
    await knowledge_module.knowledge_service.ingest([], collection="notes")
    await knowledge_module.knowledge_service.get_stats(collection="notes")

    assert (recorded["ingest"], recorded["stats"]) == ("notes", "notes")
