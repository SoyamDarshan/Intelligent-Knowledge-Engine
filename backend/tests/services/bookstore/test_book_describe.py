import json

import httpx
import pytest

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures import describe
from app.services.bookstore.figures.text.context import PageText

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


def test_a_server_error_without_a_known_phrase_is_retried(monkeypatch):
    ok = httpx.Response(200, json={"response": "A chart."})
    describer = describer_answering(monkeypatch, [httpx.Response(503, text="overloaded"), ok])
    assert describer.describe(b"png") == "A chart."


@pytest.mark.parametrize(
    "text", ["CUDA error: an illegal memory access", "cudaMalloc: out of memory"]
)
def test_a_graphics_card_error_is_retried(monkeypatch, text):
    ok = httpx.Response(200, json={"response": "A chart."})
    describer = describer_answering(monkeypatch, [httpx.Response(500, text=text), ok])
    assert describer.describe(b"png") == "A chart."


def test_the_waiting_is_bounded_and_the_error_is_the_last_one(monkeypatch):
    waits = []
    monkeypatch.setattr(describe.time, "sleep", waits.append)
    cards = [httpx.Response(500, text="CUDA error") for _ in range(len(describe._RETRY_WAITS) + 1)]
    describer = describer_answering(monkeypatch, cards)
    monkeypatch.setattr(describe.time, "sleep", waits.append)
    with pytest.raises(StoreUnavailable, match="CUDA error"):
        describer.describe(b"png")
    assert sum(waits) == sum(describe._RETRY_WAITS) <= 300


def test_a_client_error_that_names_no_card_is_not_retried(monkeypatch):
    describer = describer_answering(monkeypatch, [httpx.Response(400, text="bad image")])
    with pytest.raises(StoreUnavailable, match="bad image"):
        describer.describe(b"png")


def test_the_prompt_version_is_recorded_and_checked(monkeypatch):
    assert describer_answering(monkeypatch, []).prompt_version == describe.PROMPT_VERSION
    with pytest.raises(ValueError, match="no prompt version"):
        describe.OllamaDescriber("http://ollama", prompt_version="v99")


def sent_prompts(monkeypatch, version, context):
    sent = []
    ok = httpx.Response(200, json={"response": "A drawing.", "prompt_eval_count": 1234})
    describer = describer_answering(monkeypatch, [ok])
    describer.prompt_version = version

    def reply(request):
        sent.append(json.loads(request.content)["prompt"])
        return ok

    describer._http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(reply))
    describer.describe(b"png", context)
    return describer, sent[0]


def test_version_three_hands_over_the_book_text(monkeypatch):
    page = PageText(
        "figure-numbers", (3,), "[Text on this page, page 3]\nThe cat jumps.", 20, False
    )
    describer, prompt = sent_prompts(monkeypatch, "v3", page)
    assert prompt.startswith(describe.PROMPTS["v3"][:40])
    assert prompt.endswith("WHAT THE BOOK SAYS ABOUT THIS PAGE\n\n" + page.text)
    assert describer.version_for(page) == "v3" and describer.last_prompt_tokens == 1234


def test_version_three_falls_back_to_version_two_without_usable_text(monkeypatch):
    nothing = PageText("none", (), "", 3, False)
    for context in (nothing, None):
        describer, prompt = sent_prompts(monkeypatch, "v3", context)
        assert prompt == describe.PROMPTS["v2"]
        assert describer.version_for(context) == "v2"


def test_an_older_version_ignores_the_text(monkeypatch):
    page = PageText("nearby-text", (3,), "text", 20, False)
    describer, prompt = sent_prompts(monkeypatch, "v2", page)
    assert prompt == describe.PROMPTS["v2"] and describer.version_for(page) == "v2"


def test_a_none_from_the_text_version_is_asked_again_without_the_text(monkeypatch):
    page = PageText(
        "figure-numbers", (3,), "[Text on this page, page 3]\nThe cat jumps.", 20, False
    )
    prompts = []
    replies = iter(["NONE", "1. KIND: painting\n   SEEN: a hill"])

    def reply(request):
        prompts.append(json.loads(request.content)["prompt"])
        return httpx.Response(200, json={"response": next(replies)})

    describer = describe.OllamaDescriber("http://ollama", prompt_version="v3")
    describer._http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(reply))

    assert describer.describe(b"png", page).startswith("1. KIND: painting")
    assert prompts[1] == describe.PROMPTS["v2"] and "cat jumps" in prompts[0]
    assert describer.used_version == "v2"


def test_both_versions_saying_none_is_no_figure(monkeypatch):
    describer = describe.OllamaDescriber("http://ollama", prompt_version="v3")
    ok = httpx.Response(200, json={"response": "NONE"})
    describer._http = httpx.Client(
        base_url="http://ollama", transport=httpx.MockTransport(lambda _: ok)
    )
    page = PageText("figure-numbers", (3,), "text", 20, False)
    assert describer.describe(b"png", page) == "NONE"
