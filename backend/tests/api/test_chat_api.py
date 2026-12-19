"""Chat answers from the book store's passages and says which ones it was given."""

import json

import pytest
from fastapi.testclient import TestClient

import main
from app.api.endpoints import chat as chat_endpoint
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
def prompts(monkeypatch):
    seen = []

    async def fake_llm(prompt, history, provider="ollama", model=None):
        seen.append((prompt, history))
        yield "an "
        yield "answer"

    monkeypatch.setattr(chat_endpoint, "get_llm_response", fake_llm)
    return seen


@pytest.fixture
def client(library):
    return TestClient(main.app)


def load(library, name, text):
    library.upload(name, text.encode())
    library.join()


def test_the_answer_is_built_from_book_passages_and_lists_them(client, library, prompts):
    load(library, "Limits.txt", "A token bucket is a rate limiting algorithm.")

    response = client.post("/api/chat/", json={"message": "token bucket"})

    assert response.status_code == 200
    assert response.text == "an answer"
    assert "[1] Limits, PDF page 1:\nA token bucket" in prompts[0][0]
    assert json.loads(response.headers["X-Sources"]) == [
        {"n": 1, "book": "Limits", "year": None, "page": 1, "page_end": 1, "figure_page": None}
    ]


def test_without_books_chat_says_the_store_is_unavailable(client, prompts):
    response = client.post("/api/chat/", json={"message": "token bucket"})

    assert response.status_code == 503
    assert "book store" in response.json()["detail"]
    assert prompts == []


def test_without_rag_the_question_goes_straight_to_the_model(client, prompts):
    response = client.post("/api/chat/", json={"message": "hello", "use_rag": False})

    assert response.status_code == 200
    assert prompts[0][0] == "hello"
    assert json.loads(response.headers["X-Sources"]) == []


def test_an_unknown_provider_is_refused(client, prompts):
    response = client.post("/api/chat/", json={"message": "hi", "provider": "nope"})

    assert response.status_code == 400


def test_a_model_failure_ends_the_stream_with_a_message(client, library, monkeypatch):
    async def failing(prompt, history, provider="ollama", model=None):
        yield "partial"
        raise RuntimeError("model went away")

    monkeypatch.setattr(chat_endpoint, "get_llm_response", failing)

    response = client.post("/api/chat/", json={"message": "hi", "use_rag": False})

    assert response.text.startswith("partial")
    assert "model went away" in response.text
