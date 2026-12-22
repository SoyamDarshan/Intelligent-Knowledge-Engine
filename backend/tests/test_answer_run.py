"""The answer test's model calls, records, resume and command. Fakes only, no network."""

import json
from types import SimpleNamespace

import pytest

from app.core.settings import settings
from app.services.bookstore.search import Passage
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

    def ask(model, prompt):
        reply = replies[model]
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply, 2.0, 0.5 if model != "j" else 9.0)

    return ask


def test_good_answer_is_judged():
    record = run_case(CASE, "m", "j", fake(m=GOOD, j=MARKS))
    assert (record["correct"], record["quotes"], record["error"]) == ("yes", [True], None)
    assert record["supported"] == [True]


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
    assert pending([CASE], ["m"], [record])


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

    reply = answer_llm.ask(model, "prompt", provider)

    assert (reply.text, reply.cost) == ("hi", 0.25)
    assert (sent["api_key"], sent["extra_body"]) == ("test-key", {"provider": expected})
    assert (sent["temperature"], sent["timeout"]) == (0, 300)
    assert "api_base" not in sent


def test_ollama_requests_go_to_the_local_server_without_a_key(monkeypatch):
    sent = {}

    def completion(**kwargs):
        sent.update(kwargs)
        choice = SimpleNamespace(message=SimpleNamespace(content=None))
        return SimpleNamespace(choices=[choice], _hidden_params={})

    monkeypatch.setattr(answer_llm.litellm, "completion", completion)

    reply = answer_llm.ask("ollama/x", "prompt")

    assert (reply.text, reply.cost) == ("", None)
    assert sent["api_base"] == settings.llm.ollama_base_url
    assert "api_key" not in sent and "extra_body" not in sent


class FakeCatalog:
    def __init__(self, path):
        pass

    def books(self):
        return [SimpleNamespace(id=1, name="The B Book"), SimpleNamespace(id=2, name="Other")]

    def text_on_page(self, book_id, page):
        assert book_id == 1
        # Page 2 has no text of its own, so the piece from page 1 runs onto it.
        return [SimpleNamespace(id=7, text="reference text")]

    def close(self):
        pass


class FakeSearcher:
    def __init__(self, *args):
        pass

    def search(self, query, limit, mode):
        assert (limit, mode) == (5, "hybrid")
        return [Passage("The B Book", 2020, 1, 2, 0.1, "alpha beta")]


QUESTIONS = [
    {"group": "section", "query": "s1", "books": ["B"], "pages": [1, 2]},
    {"group": "section", "query": "s2", "books": ["B"], "pages": [1, 2]},
    {"group": "figure", "query": "f1", "books": ["B"], "pages": [9, 9]},
    {"group": "topic", "query": "t1", "books": ["B"]},
    {"group": "unrelated", "query": "u1", "books": []},
]


@pytest.fixture
def command(monkeypatch, tmp_path):
    """The command with a fake store and fake models; returns the calls made."""
    calls = []

    def ask(model, prompt, provider=None):
        calls.append((model, provider))
        return Reply(MARKS if model.endswith("j") else GOOD, 1.0, None)

    (tmp_path / "questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    monkeypatch.setattr(answers, "HERE", tmp_path)
    monkeypatch.setattr(answers, "Catalog", FakeCatalog)
    monkeypatch.setattr(answers, "Searcher", FakeSearcher)
    monkeypatch.setattr(answers, "VectorIndex", lambda config: None)
    monkeypatch.setattr(answers, "ask", ask)
    monkeypatch.setattr(settings.books, "data_dir", tmp_path)
    monkeypatch.setattr(settings.llm, "openrouter_api_key", "")
    return calls


def records_in(folder):
    return answers._read(folder / "answer-eval" / "records.jsonl")


def test_command_writes_records_report_and_review(command, tmp_path, capsys):
    assert answers.main(["--model", "m", "--judge", "j", "--limit", "1"]) == 0

    records = records_in(tmp_path)
    groups = [record["group"] for record in records]
    assert groups == ["section", "figure", "topic", "unrelated"]
    assert [record["retrieved"] for record in records] == [True, False, True, None]
    assert records[0]["reference"] == "reference text"
    out = tmp_path / "answer-eval"
    assert "| m | section |" in (out / "report.txt").read_text(encoding="utf-8")
    assert "Judge's marks" in (out / "review.md").read_text(encoding="utf-8")
    assert "| m | section |" in capsys.readouterr().out


def test_a_stopped_run_asks_only_what_is_missing(command, tmp_path):
    args = ["--model", "m", "--judge", "j", "--limit", "1"]
    answers.main(args)
    path = tmp_path / "answer-eval" / "records.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]) + lines[-1][:20], encoding="utf-8")  # cut mid-write
    command.clear()

    answers.main(args)

    assert [model for model, _ in command] == ["m", "j"]
    assert len(records_in(tmp_path)) == 4


def test_report_only_asks_nothing(command, tmp_path):
    args = ["--model", "openrouter/m", "--judge", "j", "--report-only"]
    assert answers.main(args) == 0
    assert command == []
    assert (tmp_path / "answer-eval" / "report.txt").exists()


def test_pins_reach_the_pinned_model_only(command, monkeypatch):
    monkeypatch.setattr(settings.llm, "openrouter_api_key", "test-key")
    args = ["--model", "openrouter/m", "--judge", "openrouter/j", "--limit", "1"]
    answers.main([*args, "--pin", "openrouter/j=p"])
    assert set(command) == {("openrouter/m", None), ("openrouter/j", "p")}


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--model", "m", "--judge", "m"], "judge"),
        (["--model", "openrouter/m", "--judge", "j"], "OPENROUTER_API_KEY"),
        (["--model", "m", "--judge", "openrouter/j"], "OPENROUTER_API_KEY"),
        (["--model", "m", "--judge", "j", "--pin", "m"], "--pin"),
        (["--model", "m", "--judge", "j", "--pin", "other=p"], "--pin"),
    ],
)
def test_command_refuses_bad_arguments(command, args, message):
    with pytest.raises(SystemExit) as error:
        answers.main(args)
    assert message in str(error.value)
    assert command == []


def test_a_book_that_is_not_loaded_stops_the_run(command, monkeypatch):
    monkeypatch.setattr(FakeCatalog, "books", lambda self: [])
    with pytest.raises(SystemExit) as error:
        answers.main(["--model", "m", "--judge", "j", "--limit", "1"])
    assert "no reference text" in str(error.value)
    assert command == []
