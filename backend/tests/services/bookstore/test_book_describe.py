import httpx
import pytest

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures import describe

BUSY = 'Post "http://127.0.0.1:1/tokenize": dial tcp 127.0.0.1:1: bind: no buffer space'


def describer_answering(monkeypatch, replies):
    monkeypatch.setattr(describe.time, "sleep", lambda _: None)
    describer = describe.OllamaDescriber("http://ollama")
    answers = iter(replies)

    def reply(_request):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    describer._http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(reply))
    return describer


def test_describes_a_page(monkeypatch):
    ok = httpx.Response(200, json={"response": " A diagram. "})
    assert describer_answering(monkeypatch, [ok]).describe(b"png") == "A diagram."


def test_waits_and_retries_when_ollama_runs_out_of_sockets(monkeypatch):
    ok = httpx.Response(200, json={"response": "A chart."})
    describer = describer_answering(monkeypatch, [httpx.Response(500, text=BUSY), ok])
    assert describer.describe(b"png") == "A chart."


def test_gives_up_after_the_last_wait(monkeypatch):
    busy = [httpx.Response(500, text=BUSY) for _ in range(len(describe._RETRY_WAITS) + 1)]
    with pytest.raises(StoreUnavailable, match="dial tcp"):
        describer_answering(monkeypatch, busy).describe(b"png")


def test_other_errors_fail_at_once(monkeypatch):
    describer = describer_answering(monkeypatch, [httpx.Response(404, text="no model")])
    with pytest.raises(StoreUnavailable, match="no model"):
        describer.describe(b"png")


def test_unreachable_ollama(monkeypatch):
    describer = describer_answering(monkeypatch, [httpx.ConnectError("refused")])
    with pytest.raises(StoreUnavailable, match="refused"):
        describer.describe(b"png")


def test_an_empty_answer_is_an_error(monkeypatch):
    describer = describer_answering(monkeypatch, [httpx.Response(200, json={"response": ""})])
    with pytest.raises(ValueError, match="no answer"):
        describer.describe(b"png")
