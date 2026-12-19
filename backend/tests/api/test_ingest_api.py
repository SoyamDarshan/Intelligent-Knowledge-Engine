"""Uploads go into the book store as jobs; the root route says the API is running."""

import pytest
from fastapi.testclient import TestClient

import main
from app.services.bookstore.library import Library, shared_library
from book_fakes import FakeIndex


@pytest.fixture
def library(tmp_path):
    lib = Library(tmp_path / "data", FakeIndex(), 100, 4000, 16000)
    main.app.dependency_overrides[shared_library] = lambda: lib
    yield lib
    main.app.dependency_overrides.clear()
    lib.close()


@pytest.fixture
def client(library):
    return TestClient(main.app)


def test_root_says_the_api_is_running(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "RAG Agent API is running"}


def test_an_upload_starts_a_job_that_loads_the_file(client, library):
    response = client.post(
        "/api/ingest/", files={"file": ("note.txt", b"token bucket limits", "text/plain")}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "File received and processing started"
    assert body["filename"] == "note.txt"
    library.join()
    job = client.get(f"/api/ingest/{body['job_id']}").json()
    assert job["status"] == "done"
    assert job["report"]["loaded"] == ["note"]


def test_a_folder_in_the_file_name_is_dropped(client, library, tmp_path):
    response = client.post(
        "/api/ingest/", files={"file": ("../../evil.txt", b"text", "text/plain")}
    )

    assert response.json()["filename"] == "evil.txt"
    library.join()
    assert (tmp_path / "data" / "uploads" / "evil.txt").is_file()
    assert not (tmp_path / "evil.txt").exists()


def test_a_file_type_the_store_cannot_read_is_refused(client):
    response = client.post(
        "/api/ingest/", files={"file": ("slides.pptx", b"x", "application/octet-stream")}
    )

    assert response.status_code == 400


def test_an_unknown_job_is_not_found(client):
    assert client.get("/api/ingest/missing").status_code == 404


def test_a_request_without_a_file_is_rejected(client):
    assert client.post("/api/ingest/").status_code == 422
