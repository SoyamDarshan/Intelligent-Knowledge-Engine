"""Score models' answers on the loaded books. From backend/: ``python -m evals.answers``.

Each ``--model`` answers the questions from the same passages and ``--judge`` marks the answers.
A stopped run resumes: a question a model has finished is not asked again. The records hold book
text, so they are written under BOOKS_DATA_DIR, never into the repository.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.core.settings import settings
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.search import Passage, Searcher
from app.services.bookstore.vectors import VectorIndex
from evals.answer_format import parse_answer, quote_found
from evals.answer_llm import Reply, ask
from evals.answer_prompts import answer_prompt, judge_prompt, parse_marks
from evals.answer_report import review_sheet, summarise, table
from evals.score import rank

HERE = Path(__file__).parent
SEARCH_LIMIT = 5  # what /api/chat passes on to the model

Ask = Callable[[str, str], Reply]
Record = dict[str, Any]


@dataclass(frozen=True)
class Case:
    question: dict
    passages: list[str]
    reference: str  # the text of the expected pages, "" when the question names none
    retrieved: bool | None  # search found the right pages; None for an unrelated question


def run_case(case: Case, model: str, judge: str, ask: Ask) -> Record:
    """Ask one model one question, have the judge mark the answer, and return the record."""
    record: Record = {
        "model": model,
        "group": case.question["group"],
        "query": case.question["query"],
        "retrieved": case.retrieved,
        "found": None,
        "quotes": [],
        "supported": None,
        "correct": None,
        "error": None,
        "seconds": 0.0,
        "cost": None,
        "answer": "",
        "reference": case.reference,
    }
    try:
        reply = ask(model, answer_prompt(record["query"], case.passages))
    except Exception as error:  # recorded; the run goes on and a rerun retries it
        record["error"] = _described(error)
        return record
    record.update(seconds=reply.seconds, cost=reply.cost, answer=reply.text)
    answer = parse_answer(reply.text)
    if answer is None:
        return record
    record["found"] = answer.found
    record["quotes"] = [quote_found(claim, case.passages) for claim in answer.claims]
    if not answer.found:
        # A refusal has no claims to judge, and is wrong when the pages answer the question.
        record["correct"] = "no" if case.reference else None
        return record
    try:
        marked = ask(judge, judge_prompt(record["query"], case.reference, answer))
    except Exception as error:
        # Kept apart from "error", which the report counts against the model under test.
        record["judge_error"] = _described(error)
        return record
    marks = parse_marks(marked.text, len(answer.claims))
    if marks is not None:
        record["supported"] = list(marks.supported)
        record["correct"] = marks.correct if case.reference else None
    return record


def _described(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"


def latest(records: Sequence[Record]) -> list[Record]:
    """The last record of each model and question: a retry is appended after the failed one."""
    return list({(r["model"], r["query"]): r for r in records}.values())


def pending(
    cases: Sequence[Case], models: Sequence[str], done: Sequence[Record]
) -> list[tuple[Case, str]]:
    """What still has to be asked, one model at a time so a local model stays loaded."""
    finished = {
        (r["model"], r["query"])
        for r in latest(done)
        if not r["error"] and not r.get("judge_error")
    }
    return [
        (case, model)
        for model in models
        for case in cases
        if (model, case.question["query"]) not in finished
    ]


def _questions(limit: int | None) -> list[dict]:
    """The eval questions; with a limit, the first ones of each group."""
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    selected = []
    for question in questions:
        counts[question["group"]] = counts.get(question["group"], 0) + 1
        if limit is None or counts[question["group"]] <= limit:
            selected.append(question)
    return selected


def _cases(questions: Sequence[dict]) -> list[Case]:
    """Search once per question, so every model gets the same passages."""
    config = settings.books
    catalog = Catalog(config.data_dir / "books.db")
    searcher = Searcher(catalog, VectorIndex(config), config.section_chars, config.result_chars)
    try:
        # The references come first: a missing book stops the run before anything is searched.
        references = [_reference(catalog, question) for question in questions]
        return [_case(searcher, q, ref) for q, ref in zip(questions, references, strict=True)]
    except StoreUnavailable as error:
        sys.exit(f"book store unavailable: {error}")
    finally:
        catalog.close()


def _case(searcher: Searcher, question: dict, reference: str) -> Case:
    found = searcher.search(question["query"], SEARCH_LIMIT, mode="hybrid")
    retrieved = rank(question, [asdict(p) for p in found]) > 0 if question["books"] else None
    return Case(question, [_passage(p) for p in found], reference, retrieved)


def _passage(found: Passage) -> str:
    """A passage headed as the chat prompt heads it."""
    pages = (
        f"PDF page {found.page}"
        if found.page == found.page_end
        else f"PDF pages {found.page}-{found.page_end}"
    )
    year = f" ({found.year})" if found.year and str(found.year) not in found.book else ""
    return f"{found.book}{year}, {pages}:\n{found.text}"


def _reference(catalog: Catalog, question: dict) -> str:
    """The book's text on the expected pages."""
    if "pages" not in question:
        return ""
    first, last = question["pages"]
    pieces: dict[int, str] = {}  # by id: a piece running over pages comes back for each
    for book in catalog.books():
        if any(name.lower() in book.name.lower() for name in question["books"]):
            for page in range(first, last + 1):
                pieces.update((p.id, p.text) for p in catalog.text_on_page(book.id, page))
    if not pieces:
        sys.exit(f"no reference text, is the book loaded? {question['books']} {question['query']}")
    return "\n".join(pieces.values())


def _read(path: Path) -> list[Record]:
    """The records written so far. A line cut off by a stopped run is skipped."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def _append(path: Path, record: Record) -> None:
    cut_off = path.exists() and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(("\n" if cut_off else "") + json.dumps(record) + "\n")


def _run(args: argparse.Namespace, questions: Sequence[dict], path: Path) -> None:
    pins = dict(args.pin)

    def call(model: str, prompt: str) -> Reply:
        return ask(model, prompt, pins.get(model))

    todo = pending(_cases(questions), args.model, _read(path))
    for number, (case, model) in enumerate(todo, 1):
        record = run_case(case, model, args.judge, call)
        _append(path, record)
        failure = record["error"] or record.get("judge_error") or "ok"
        sys.stdout.write(f"{number}/{len(todo)} {model} {record['group']}: {failure[:200]}\n")
        sys.stdout.flush()


def _report(args: argparse.Namespace, questions: Sequence[dict], folder: Path) -> None:
    """Write the table and the review sheet for the models and questions asked for."""
    queries = {question["query"] for question in questions}
    records = [
        r
        for r in latest(_read(folder / "records.jsonl"))
        if r["model"] in args.model and r["query"] in queries
    ]
    scores = table(summarise(records))
    (folder / "report.txt").write_text(scores + "\n", encoding="utf-8")
    (folder / "review.md").write_text(review_sheet(records) + "\n", encoding="utf-8")
    sys.stdout.write(f"{scores}\nwritten to {folder}\n")


def _pin(value: str) -> tuple[str, str]:
    model, separator, provider = value.partition("=")
    if not (model and separator and provider):
        sys.exit(f"--pin takes MODEL=PROVIDER, not {value!r}")
    return model, provider


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", required=True, help="repeat to compare")
    parser.add_argument("--judge", required=True, help="marks the answers; not a tested model")
    parser.add_argument("--pin", action="append", default=[], type=_pin, metavar="MODEL=PROVIDER")
    parser.add_argument("--limit", type=int, help="only the first N questions of each group")
    parser.add_argument("--report-only", action="store_true", help="ask nothing, only report")
    args = parser.parse_args(argv)
    args.model = list(dict.fromkeys(args.model))
    if args.judge in args.model:
        sys.exit("the judge must not be one of the tested models")
    for model, _ in args.pin:
        if model not in (*args.model, args.judge) or not model.startswith("openrouter/"):
            sys.exit(f"--pin {model}: not an openrouter/ model given to --model or --judge")
    remote = any(m.startswith("openrouter/") for m in (*args.model, args.judge))
    if remote and not args.report_only and not settings.llm.openrouter_api_key:
        sys.exit("set OPENROUTER_API_KEY in .env to ask openrouter/ models")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = _arguments(argv)
    folder = settings.books.data_dir / "answer-eval"
    folder.mkdir(parents=True, exist_ok=True)
    questions = _questions(args.limit)
    if not args.report_only:
        _run(args, questions, folder / "records.jsonl")
    _report(args, questions, folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
