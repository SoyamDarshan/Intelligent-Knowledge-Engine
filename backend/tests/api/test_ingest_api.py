"""HTTP behaviour of the ingest endpoint and the root route stays as clients expect."""

import os

import pytest
from fastapi.testclient import TestClient

import main
from app.api.endpoints import ingest as ingest_endpoint
from app.core.settings import Settings
from app.services import ingestion as ingestion_module


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    monkeypatch.delenv("CHUNKING_STRATEGY", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ingest_endpoint, "UPLOAD_DIR", str(tmp_path))


@pytest.fixture
def client():
    return TestClient(main.app)


class TestRoot:
    def test_root_says_the_api_is_running(self, client):
        response = client.get("/")

        assert response.status_code == 200
        assert response.json() == {"message": "RAG Agent API is running"}


class TestUpload:
    def test_the_response_and_background_call_are_unchanged(self, client, monkeypatch, tmp_path):
        calls = []

        async def fake_process(file_path, filename):
            calls.append((file_path, filename))
            return 1

        monkeypatch.setattr(ingest_endpoint.ingestion_service, "process_file_path", fake_process)

        response = client.post(
            "/api/ingest/", files={"file": ("note.txt", b"hello world", "text/plain")}
        )

        assert response.status_code == 200
        assert response.json() == {
            "message": "File received and processing started",
            "filename": "note.txt",
        }
        assert (tmp_path / "note.txt").read_bytes() == b"hello world"
        assert calls == [(os.path.join(str(tmp_path), "note.txt"), "note.txt")]

    def test_a_request_without_a_file_is_rejected(self, client):
        assert client.post("/api/ingest/").status_code == 422

    def test_an_uploaded_markdown_file_is_chunked_by_the_configured_strategy(
        self, client, monkeypatch
    ):
        stored = []

        class RecordingStore:
            async def embed_and_store(self, text, meta, collection=None, point_id=None):
                stored.append((text, meta["heading"], meta["section_id"]))

            async def delete_source_except(self, source, keep_ids, collection=None):
                pass

        monkeypatch.setenv("CHUNKING_STRATEGY", "section")
        monkeypatch.setattr(ingestion_module, "settings", Settings())
        monkeypatch.setattr(ingestion_module, "vector_store", RecordingStore())

        response = client.post(
            "/api/ingest/",
            files={"file": ("guide.md", b"# Guide\n\nHello there. Welcome.", "text/markdown")},
        )

        assert response.status_code == 200
        assert stored == [("Hello there. Welcome.", "Guide", "guide.md:p0:s1")]
