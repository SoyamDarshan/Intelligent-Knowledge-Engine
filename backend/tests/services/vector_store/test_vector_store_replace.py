"""Storing under a chosen id, and pruning what an earlier ingestion of a source left behind."""

import pytest

from app.core.settings import Settings
from app.services import vector_store as vector_store_module


class FakeQdrantClient:
    def __init__(self, host, port):
        self.upserts = []
        self.deletes = []

    def get_collections(self):
        from types import SimpleNamespace

        return SimpleNamespace(collections=[SimpleNamespace(name="documents")])

    def create_collection(self, collection_name, vectors_config):
        pass

    def upsert(self, collection_name, points):
        self.upserts.append((collection_name, points))

    def delete(self, collection_name, points_selector):
        self.deletes.append((collection_name, points_selector))


class FakeEmbeddings:
    def __init__(self, base_url, model):
        pass

    def embed_query(self, text):
        return [0.5]


@pytest.fixture
def service(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vector_store_module, "settings", Settings())
    monkeypatch.setattr(vector_store_module, "QdrantClient", FakeQdrantClient)
    monkeypatch.setattr(vector_store_module, "OllamaEmbeddings", FakeEmbeddings)
    return vector_store_module.VectorStoreService()


class TestStoringUnderAnId:
    @pytest.mark.asyncio
    async def test_a_given_id_is_used(self, service):
        await service.embed_and_store("text", {"source": "a.md"}, point_id="abc123")

        ((_, points),) = service.client.upserts
        assert points[0].id == "abc123"
        assert points[0].payload == {"content": "text", "source": "a.md"}

    @pytest.mark.asyncio
    async def test_without_an_id_a_fresh_one_is_made_each_time(self, service):
        await service.embed_and_store("text", {})
        await service.embed_and_store("text", {})

        first, second = (points[0].id for _, points in service.client.upserts)
        assert first != second and len(first) == 32


class TestPruningASource:
    @pytest.mark.asyncio
    async def test_deletes_the_sources_points_except_the_ones_kept(self, service):
        await service.delete_source_except("a.md", ["id1", "id2"])

        ((collection, selector),) = service.client.deletes
        assert collection == "documents"
        assert [c.key for c in selector.filter.must] == ["source"]
        assert selector.filter.must[0].match.value == "a.md"
        assert selector.filter.must_not[0].has_id == ["id1", "id2"]

    @pytest.mark.asyncio
    async def test_with_nothing_to_keep_it_deletes_the_whole_source(self, service):
        await service.delete_source_except("a.md", [])

        ((_, selector),) = service.client.deletes
        assert selector.filter.must_not is None
        assert selector.filter.must[0].match.value == "a.md"

    @pytest.mark.asyncio
    async def test_an_explicit_collection_is_used(self, service):
        await service.delete_source_except("a.md", ["x"], collection="notes")

        assert service.client.deletes[0][0] == "notes"
