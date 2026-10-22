"""Fixtures for the ingestion tests: a fake vector store and settings built from the environment."""

import pytest

from app.core.settings import Settings
from app.services import ingestion as ingestion_module


class FakeVectorStore:
    """Keeps what would be in Qdrant (``points``) and a log of the calls made (``stored``)."""

    def __init__(self):
        self.points = {}
        self.stored = []
        self.prunes = []
        self.fail_on_store = None  # raise on this (1-based) store call

    async def embed_and_store(self, text, meta, collection=None, point_id=None):
        if self.fail_on_store == len(self.stored) + 1:
            raise RuntimeError("embedding failed")
        point_id = point_id or f"auto{len(self.stored)}"
        self.stored.append({"text": text, "meta": meta, "collection": collection, "id": point_id})
        self.points[point_id] = {"text": text, "meta": meta}

    async def delete_source_except(self, source, keep_ids, collection=None):
        self.prunes.append({"source": source, "keep": list(keep_ids), "collection": collection})
        for point_id in [
            i
            for i, p in self.points.items()
            if p["meta"].get("source") == source and i not in keep_ids
        ]:
            del self.points[point_id]

    def texts_of(self, source):
        return sorted(p["text"] for p in self.points.values() if p["meta"]["source"] == source)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    for name in ("CHUNKING_STRATEGY", "CHUNKING_MAX_CHARS", "CHUNKING_OVERLAP_CHARS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def configure(monkeypatch):
    """Apply environment variables and rebuild the settings the ingestion module uses."""

    def apply(**env):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        monkeypatch.setattr(ingestion_module, "settings", Settings())

    apply()
    return apply


@pytest.fixture
def store(monkeypatch, configure):
    fake = FakeVectorStore()
    monkeypatch.setattr(ingestion_module, "vector_store", fake)
    return fake
