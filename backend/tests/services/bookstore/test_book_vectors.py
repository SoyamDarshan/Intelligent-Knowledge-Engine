import httpx  # noqa: I001 baseline
import pytest

from app.core.settings.books import BooksSettings
from app.services.bookstore import vectors
from app.services.bookstore.errors import StoreUnavailable

BUSY = 'Post "http://127.0.0.1:1/tokenize": dial tcp 127.0.0.1:1: bind: no buffer space'


def index_answering(monkeypatch, responses):
    monkeypatch.setattr(vectors, "QdrantClient", lambda **_: None)
    monkeypatch.setattr(vectors.time, "sleep", lambda _: None)
    index = vectors.VectorIndex(BooksSettings())
    replies = iter(responses)
    index._http = httpx.Client(
        base_url="http://ollama", transport=httpx.MockTransport(lambda _: next(replies))
    )
    return index


def test_waits_and_retries_when_ollama_runs_out_of_sockets(monkeypatch):
    ok = httpx.Response(200, json={"embeddings": [[1.0]]})
    index = index_answering(monkeypatch, [httpx.Response(500, text=BUSY), ok])

    assert index.embed("Book", ["text"]) == [[1.0]]


def test_other_ollama_errors_fail_at_once(monkeypatch):
    index = index_answering(monkeypatch, [httpx.Response(404, text="model not found")])

    with pytest.raises(StoreUnavailable, match="model not found"):
        index.embed("Book", ["text"])


def test_gives_up_after_the_last_wait(monkeypatch):
    busy = [httpx.Response(500, text=BUSY) for _ in range(len(vectors._RETRY_WAITS) + 1)]
    index = index_answering(monkeypatch, busy)

    with pytest.raises(StoreUnavailable, match="dial tcp"):
        index.embed("Book", ["text"])
