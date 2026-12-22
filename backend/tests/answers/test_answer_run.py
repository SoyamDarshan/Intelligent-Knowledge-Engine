"""The answer test's model calls, records, resume and command. Fakes only, no network."""

import json
from types import SimpleNamespace

import pytest

from app.core.settings import settings
from evals import answer_llm, answers
from evals.answer_llm import Reply
from evals.answers import Case, pending, run_case

QUESTION = {"group": "section", "query": "q", "books": ["B"], "pages": [1, 2]}
CASE = Case(QUESTION, ["alpha beta"], "ref", True)
TOPIC = Case({"group": "topic", "query": "t", "books": ["B"]}, ["alpha beta"], "", True)
GOOD = '{"found": true, "claims": [{"text": "A.", "source": 1, "quote": "alpha"}]}'
MARKS = '{"correct": "yes", "supported": [true]}'
REFUSAL = '{"found": false, "claims": []}'


def fake(**replies):
    """An `ask` that answers by model name; an unlisted model fails the test."""

    def ask(model, prompt, schema=None):
        reply = replies[model]
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply, 2.0, 0.5 if model != "j" else 9.0)

    return ask


def test_good_answer_is_judged():
    record = run_case(CASE, "m", "j", fake(m=GOOD, j=MARKS))
    assert (record["correct"], record["quotes"], record["error"]) == ("yes", [True], None)
    assert record["supported"] == [True]
    assert record["judge_cost"] == 9.0


def test_record_holds_the_model_call_and_reference():
    record = run_case(CASE, "m", "j", fake(m=GOOD, j=MARKS))
    assert (record["model"], record["group"], record["query"]) == ("m", "section", "q")
    assert (record["retrieved"], record["found"], record["reference"]) == (True, True, "ref")
    assert (record["seconds"], record["cost"], record["answer"]) == (2.0, 0.5, GOOD)


def test_bad_shape_skips_the_judge():
    record = run_case(CASE, "m", "j", fake(m="no idea"))
    assert record["found"] is None and record["correct"] is None
    assert (record["error"], record["answer"]) == (None, "no idea")


def test_failing_call_is_recorded():
    record = run_case(CASE, "m", "j", fake(m=TimeoutError("slow")))
    assert record["error"].startswith("TimeoutError")


def test_refusal_is_not_judged():
    assert run_case(CASE, "m", "j", fake(m=REFUSAL))["found"] is False


def test_refusing_an_answerable_question_is_wrong():
    assert run_case(CASE, "m", "j", fake(m=REFUSAL))["correct"] == "no"


def test_refusing_without_a_reference_has_no_correctness():
    assert run_case(TOPIC, "m", "j", fake(m=REFUSAL))["correct"] is None


def test_without_a_reference_correct_is_dropped():
    record = run_case(TOPIC, "m", "j", fake(m=GOOD, j=MARKS))
    assert (record["correct"], record["supported"]) == (None, [True])


@pytest.mark.parametrize("marks", ['{"correct": null, "supported": [true]}', "unreadable"])
def test_a_case_the_judge_does_not_mark_stays_unjudged(marks):
    record = run_case(CASE, "m", "j", fake(m=GOOD, j=marks))
    assert (record["correct"], record["error"]) == (None, None)


def test_failing_judge_is_not_the_models_failure():
    record = run_case(CASE, "m", "j", fake(m=GOOD, j=TimeoutError("slow")))
    assert (record["found"], record["quotes"], record["error"]) == (True, [True], None)
    assert (record["supported"], record["correct"]) == (None, None)
    assert record["judge_error"].startswith("TimeoutError")
    assert pending([CASE], ["m"], [record], "j")


def test_the_api_key_never_reaches_a_record(monkeypatch):
    monkeypatch.setattr(settings.llm, "openrouter_api_key", "sk-secret")
    for replies in (
        {"m": ValueError("bad key sk-secret")},
        {"m": GOOD, "j": ValueError("bad key sk-secret")},
    ):
        record = run_case(CASE, "m", "j", fake(**replies))
        assert "sk-secret" not in json.dumps(record)
        assert "ValueError: bad key [key]" in json.dumps(record)


def test_quotes_are_checked_against_the_text_without_its_heading():
    case = Case(QUESTION, ["alpha beta"], "ref", True, ("Gamma Book, PDF page 1:",))
    prompts = []

    def ask(model, prompt, schema=None):
        prompts.append(prompt)
        return Reply(GOOD.replace('"alpha"', '"Gamma Book"') if model == "m" else MARKS, 1.0, None)

    record = run_case(case, "m", "j", ask)

    assert record["quotes"] == [False]
    assert "Gamma Book, PDF page 1:\nalpha beta" in prompts[0]


@pytest.mark.parametrize(("chars", "window"), [(100, 16384), (17000, 16384), (48000, 32768)])
def test_ollama_context_window_fits_the_prompt(monkeypatch, chars, window):
    sent = {}

    def completion(**kwargs):
        sent.update(kwargs)
        choice = SimpleNamespace(message=SimpleNamespace(content="hi"))
        return SimpleNamespace(choices=[choice], _hidden_params={})

    monkeypatch.setattr(answer_llm.litellm, "completion", completion)

    answer_llm.ask("ollama/x", "p" * chars, {})

    assert sent["num_ctx"] == window


def test_pending_skips_done_and_retries_errors():
    done = [{"model": "a", "query": "q", "error": None}, {"model": "b", "query": "q", "error": "x"}]
    assert [model for _, model in pending([CASE], ["a", "b"], done)] == ["b"]


def test_a_later_success_replaces_the_failed_record():
    done = [{"model": "a", "query": "q", "error": "x"}, {"model": "a", "query": "q", "error": None}]
    assert pending([CASE], ["a"], done) == []
    assert answers.latest(done) == [done[1]]


@pytest.mark.parametrize(
    ("model", "provider", "expected"),
    [
        ("openrouter/a/b", None, {"data_collection": "deny"}),
        (
            "openrouter/a/b",
            "p",
            {"data_collection": "deny", "order": ["p"], "allow_fallbacks": False},
        ),
    ],
)
def test_openrouter_requests_deny_data_collection(monkeypatch, model, provider, expected):
    sent = {}

    def completion(**kwargs):
        sent.update(kwargs)
        message = SimpleNamespace(content="hi")
        choice = SimpleNamespace(message=message)
        return SimpleNamespace(choices=[choice], _hidden_params={"response_cost": 0.25})

    monkeypatch.setattr(answer_llm.litellm, "completion", completion)
    monkeypatch.setattr(settings.llm, "openrouter_api_key", "test-key")

    reply = answer_llm.ask(model, "prompt", {}, provider)

    assert (reply.text, reply.cost) == ("hi", 0.25)
    assert (sent["api_key"], sent["extra_body"]) == ("test-key", {"provider": expected})
    assert (sent["temperature"], sent["timeout"]) == (0, 900)
    assert "api_base" not in sent and "num_ctx" not in sent


def test_ollama_requests_go_to_the_local_server_without_a_key(monkeypatch):
    sent = {}

    def completion(**kwargs):
        sent.update(kwargs)
        choice = SimpleNamespace(message=SimpleNamespace(content=None))
        return SimpleNamespace(choices=[choice], _hidden_params={})

    monkeypatch.setattr(answer_llm.litellm, "completion", completion)

    reply = answer_llm.ask("ollama/x", "prompt", {})
    assert sent["think"] is False

    assert (reply.text, reply.cost) == ("", None)
    assert sent["api_base"] == settings.llm.ollama_base_url
    assert "api_key" not in sent and "extra_body" not in sent
