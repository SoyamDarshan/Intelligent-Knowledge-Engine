"""Chat searches for a follow-up question rewritten so that it stands on its own."""

import json

import pytest
from fastapi.testclient import TestClient

import main
from app.api.endpoints import chat as chat_endpoint
from app.services.bookstore.library import Library, shared_library
from book_fakes import FakeIndex

TYPED = "how does it work?"
REWRITTEN = "token bucket"
HISTORY = [
    {"role": role, "content": f"{role} {turn}"}
    for turn in range(1, 5)
    for role in ("user", "assistant")
]
LAST_THREE_TURNS = HISTORY[2:]


@pytest.fixture
def library(tmp_path):
    lib = Library(tmp_path / "data", FakeIndex(), 100, 4000, 16000)
    lib.upload("Limits.txt", b"A token bucket is a rate limiting algorithm.")
    lib.join()
    main.app.dependency_overrides[shared_library] = lambda: lib
    yield lib
    main.app.dependency_overrides.clear()
    lib.close()


@pytest.fixture
def prompts(monkeypatch):
    seen = []

    async def fake_llm(prompt, history, provider="ollama", model=None):
        seen.append((prompt, history))
        yield "an answer"

    monkeypatch.setattr(chat_endpoint, "get_llm_response", fake_llm)
    return seen


@pytest.fixture
def rewrite(monkeypatch):
    """Set ``answer`` to what the rewrite gives; ``calls`` holds what it was asked."""

    class Rewrite:
        answer = REWRITTEN
        calls = []

    async def fake_rewrite(question, history, provider="ollama", model=None):
        Rewrite.calls.append((question, history, provider, model))
        return Rewrite.answer

    monkeypatch.setattr(chat_endpoint, "standalone_question", fake_rewrite)
    return Rewrite


@pytest.fixture
def client(library):
    return TestClient(main.app)


def ask(client, **fields):
    response = client.post("/api/chat/", json={"message": TYPED, "history": HISTORY, **fields})
    assert response.status_code == 200
    return response


def test_r13_searches_for_the_rewritten_question(client, prompts, rewrite):
    response = ask(client)

    assert "[1] Limits, PDF page 1:\nA token bucket" in prompts[0][0]
    assert [source["book"] for source in json.loads(response.headers["X-Sources"])] == ["Limits"]
    assert response.headers["X-Searched-For"] == json.dumps(REWRITTEN)


def test_r14_the_prompt_ends_with_the_question_as_typed(client, prompts, rewrite):
    ask(client)

    assert prompts[0][0].endswith(TYPED)
    assert not prompts[0][0].endswith(REWRITTEN)


def test_r15_an_unchanged_question_sends_no_searched_for_header(client, prompts, rewrite):
    rewrite.answer = TYPED

    response = ask(client)

    assert "X-Searched-For" not in response.headers


def test_r16_a_rewrite_outside_ascii_fits_the_header(client, prompts, rewrite):
    rewrite.answer = "What is Zoë's rule?"

    response = ask(client)

    assert response.headers["X-Searched-For"].isascii()
    assert json.loads(response.headers["X-Searched-For"]) == "What is Zoë's rule?"


def test_r17_the_answering_model_gets_the_last_three_turns(client, prompts, rewrite):
    ask(client)

    assert prompts[0][1] == LAST_THREE_TURNS
    assert rewrite.calls[0][1] == HISTORY


def test_r18_without_rag_nothing_is_rewritten(client, prompts, rewrite):
    response = ask(client, use_rag=False)

    assert rewrite.calls == []
    assert "X-Searched-For" not in response.headers
    assert prompts[0][1] == LAST_THREE_TURNS


def test_r19_the_rewrite_uses_the_chosen_provider_and_model(client, prompts, rewrite):
    ask(client, provider="openai", model="m")

    assert rewrite.calls == [(TYPED, HISTORY, "openai", "m")]


def test_r20_the_frontend_can_read_both_headers(client):
    response = client.get("/", headers={"Origin": "http://localhost:3000"})

    exposed = response.headers["access-control-expose-headers"]
    assert "X-Sources" in exposed
    assert "X-Searched-For" in exposed
