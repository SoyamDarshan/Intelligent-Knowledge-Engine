"""The answer test's command: resume, files and arguments. Fake store and models, no network."""

import json
from types import SimpleNamespace

import pytest

from app.core.settings import settings
from app.services.bookstore.search import Passage
from evals import answer_files, answer_inputs, answers
from evals.answer_llm import Reply

GOOD = '{"found": true, "claims": [{"text": "A.", "source": 1, "quote": "alpha"}]}'
MARKS = '{"correct": "yes", "supported": [true]}'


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

    def ask(model, prompt, schema=None, provider=None):
        calls.append((model, provider))
        return Reply(MARKS if model.endswith("j") else GOOD, 1.0, None)

    (tmp_path / "questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    monkeypatch.setattr(answer_inputs, "HERE", tmp_path)
    monkeypatch.setattr(answer_inputs, "Catalog", FakeCatalog)
    monkeypatch.setattr(answer_inputs, "Searcher", FakeSearcher)
    monkeypatch.setattr(answer_inputs, "VectorIndex", lambda config: None)
    monkeypatch.setattr(answers, "ask", ask)
    monkeypatch.setattr(settings.books, "data_dir", tmp_path)
    monkeypatch.setattr(settings.llm, "openrouter_api_key", "")
    return calls


def records_in(folder):
    return answers.latest(answer_files.read_records(folder / "answer-eval" / "records.jsonl"))


ARGS = ["--model", "ollama/m", "--judge", "ollama/j", "--limit", "1"]


def test_command_writes_records_report_and_review(command, tmp_path, capsys):
    assert answers.main(ARGS) == 0

    records = records_in(tmp_path)
    groups = [record["group"] for record in records]
    assert groups == ["section", "figure", "topic", "unrelated"]
    assert [record["retrieved"] for record in records] == [True, False, True, None]
    assert {record["judge"] for record in records} == {"ollama/j"}
    assert records[0]["reference"] == "reference text"
    out = tmp_path / "answer-eval"
    assert "| ollama/m | section |" in (out / "report.txt").read_text(encoding="utf-8")
    assert "Judge's marks" in (out / "review.md").read_text(encoding="utf-8")
    assert "| ollama/m | section |" in capsys.readouterr().out


def stop_before_line(folder, back):
    """Cut the records off partway into the `back`th line from the end."""
    path = folder / "answer-eval" / "records.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-back]) + lines[-back][:20], encoding="utf-8")


def test_a_run_stopped_while_judging_keeps_the_paid_answer(command, tmp_path):
    answers.main(ARGS)
    stop_before_line(tmp_path, 1)  # the marks of the last question
    command.clear()

    answers.main(ARGS)

    assert [model for model, _ in command] == ["ollama/j"]
    assert records_in(tmp_path)[-1]["supported"] == [True]


def test_a_run_stopped_while_saving_an_answer_asks_it_again(command, tmp_path):
    answers.main(ARGS)
    stop_before_line(tmp_path, 5)  # the answer to the last question, before any marks
    command.clear()

    answers.main(ARGS)

    assert [model for model, _ in command] == ["ollama/m"] + ["ollama/j"] * 4
    assert len(records_in(tmp_path)) == 4


def test_a_finished_run_asks_nothing(command):
    answers.main(ARGS)
    command.clear()
    answers.main(ARGS)
    assert command == []


def test_a_failed_judge_is_retried_without_asking_the_model(command, monkeypatch, tmp_path):
    working = answers.ask

    def judge_down(model, prompt, schema=None, provider=None):
        if model == "ollama/j":
            raise TimeoutError("slow")
        return working(model, prompt, schema, provider)

    monkeypatch.setattr(answers, "ask", judge_down)
    answers.main(ARGS)
    assert records_in(tmp_path)[0]["judge_error"].startswith("TimeoutError")
    monkeypatch.setattr(answers, "ask", working)
    command.clear()

    answers.main(ARGS)

    assert [model for model, _ in command] == ["ollama/j"] * 4
    first = records_in(tmp_path)[0]
    assert (first["correct"], "judge_error" in first) == ("yes", False)


def test_another_judge_rejudges_the_saved_answers(command, tmp_path):
    answers.main(ARGS)
    command.clear()

    answers.main(["--model", "ollama/m", "--judge", "ollama/other-j", "--limit", "1"])

    assert [model for model, _ in command] == ["ollama/other-j"] * 4
    assert {record["judge"] for record in records_in(tmp_path)} == {"ollama/other-j"}


def test_the_report_leaves_out_another_judges_marks(command, tmp_path):
    answers.main(ARGS)
    answers.main(["--model", "ollama/m", "--judge", "ollama/x", "--limit", "1", "--report-only"])
    report = (tmp_path / "answer-eval" / "report.txt").read_text(encoding="utf-8")
    row = next(line for line in report.splitlines() if "| section |" in line)
    cells = [cell.strip() for cell in row.split("|")]
    header = [cell.strip() for cell in report.splitlines()[0].split("|")]
    assert cells[header.index("judged")] == "0.00"
    assert cells[header.index("correct")] == "0.00"


def test_a_marked_up_review_sheet_is_kept(command, tmp_path):
    answers.main(ARGS)
    review = tmp_path / "answer-eval" / "review.md"
    sheet = review.read_text(encoding="utf-8")
    review.write_text(sheet + "my marks", encoding="utf-8")

    answers.main(ARGS)
    answers.main(ARGS)

    assert review.read_text(encoding="utf-8") == sheet + "my marks"
    others = sorted(path.name for path in review.parent.glob("review*.md"))
    assert others == ["review-2.md", "review.md"]
    assert (review.parent / "review-2.md").read_text(encoding="utf-8") == sheet


def test_report_only_asks_nothing(command, tmp_path):
    args = ["--model", "openrouter/m", "--judge", "ollama/j", "--report-only"]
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
        (["--model", "ollama/m", "--judge", "ollama/m"], "judge"),
        (["--model", "openrouter/m", "--judge", "ollama/j"], "OPENROUTER_API_KEY"),
        (["--model", "ollama/m", "--judge", "openrouter/j"], "OPENROUTER_API_KEY"),
        (["--model", "gpt-4o", "--judge", "ollama/j"], "ollama/ or openrouter/"),
        (["--model", "ollama/m", "--judge", "anthropic/claude"], "ollama/ or openrouter/"),
        (["--model", "ollama/gpt-oss:120b-cloud", "--judge", "ollama/j"], "cloud"),
        (["--model", "ollama/m", "--judge", "ollama/kimi:Cloud"], "cloud"),
        (["--model", "ollama/m", "--judge", "ollama/j", "--pin", "ollama/m"], "--pin"),
        (["--model", "ollama/m", "--judge", "ollama/j", "--pin", "other=p"], "--pin"),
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
        answers.main(ARGS)
    assert "no reference text" in str(error.value)
    assert command == []
