"""Score models' answers on the loaded books. From backend/: ``python -m evals.answers``.

Each ``--model`` answers the questions from the same passages and ``--judge`` marks the answers.
A stopped run resumes: an answer is saved before it is judged, and is not asked for again. The
records hold book text, so they are written under BOOKS_DATA_DIR, never into the repository.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from app.core.settings import settings
from evals import answer_inputs
from evals.answer_files import append_record, read_records, write_report
from evals.answer_format import parse_answer, quote_found
from evals.answer_inputs import Case
from evals.answer_llm import Reply, ask
from evals.answer_prompts import (
    answer_prompt,
    answer_schema,
    judge_prompt,
    marks_schema,
    parse_marks,
)
from evals.answer_report import review_sheet, summarise, table

PREFIXES = ("ollama/", "openrouter/")  # the only routes ``ask`` can keep book text private on

Ask = Callable[[str, str, dict[str, Any]], Reply]
Record = dict[str, Any]


def run_case(case: Case, model: str, judge: str, ask: Ask) -> Record:
    """Ask one model one question, have the judge mark the answer, and return the record."""
    record = _answered(case, model, judge, ask)
    return _judged(case, record, judge, ask) if _unmarked(record, judge) else record


def _answered(case: Case, model: str, judge: str, ask: Ask) -> Record:
    """The record of the model's answer. ``judge`` stays None while a judge still has to see it."""
    record: Record = {
        "model": model,
        "judge": judge,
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
        "judge_cost": None,
        "answer": "",
        "reference": case.reference,
        "key": list(case.key),
    }
    try:
        reply = ask(model, answer_prompt(record["query"], case.shown()), answer_schema())
    except Exception as error:  # recorded; the run goes on and a rerun retries it
        record["error"] = _described(error)
        return record
    record.update(seconds=reply.seconds, cost=reply.cost, answer=reply.text)
    answer = parse_answer(reply.text)
    if answer is None:
        return record
    record["found"] = answer.found
    record["quotes"] = [quote_found(claim, case.passages) for claim in answer.claims]
    if answer.found:
        record["judge"] = None
    else:
        # A refusal has no claims to judge, and is wrong when the pages answer the question.
        record["correct"] = "no" if case.reference else None
    return record


def _judged(case: Case, saved: Record, judge: str, ask: Ask) -> Record:
    """A copy of an answered record with this judge's marks."""
    record = {**saved, "judge": None, "supported": None, "correct": None, "judge_cost": None}
    record.pop("judge_error", None)
    answer = parse_answer(record["answer"])
    if answer is None:  # not reached: only answers that parsed are marked as found
        return record
    try:
        prompt = judge_prompt(record["query"], case.reference, answer, case.key)
        marked = ask(judge, prompt, marks_schema(len(answer.claims)))
    except Exception as error:
        # Kept apart from "error", which the report counts against the model under test.
        record["judge_error"] = _described(error)
        return record
    record.update(judge=judge, judge_cost=marked.cost)
    marks = parse_marks(marked.text, len(answer.claims))
    if marks is not None:
        record["supported"] = list(marks.supported)
        record["correct"] = marks.correct if case.reference else None
    return record


def _described(error: Exception) -> str:
    """The error as it is stored and printed, without the key a provider may echo back."""
    text = f"{type(error).__name__}: {error}"
    key = settings.llm.openrouter_api_key
    return text.replace(key, "[key]") if key else text


def _unmarked(record: Record, judge: str) -> bool:
    """Whether there is an answer this judge has not marked."""
    return record["found"] is True and record.get("judge") != judge


def latest(records: Sequence[Record]) -> list[Record]:
    """The last record of each model and question: each step is appended after the earlier one."""
    return list({(r["model"], r["query"]): r for r in records}.values())


def pending(
    cases: Sequence[Case], models: Sequence[str], done: Sequence[Record], judge: str | None = None
) -> list[tuple[Case, str]]:
    """What still has to be asked or judged, one model at a time so a local model stays loaded."""
    finished = {
        (r["model"], r["query"])
        for r in latest(done)
        if not r["error"] and not (judge and _unmarked(r, judge))
    }
    return [
        (case, model)
        for model in models
        for case in cases
        if (model, case.question["query"]) not in finished
    ]


def _run(args: argparse.Namespace, questions: Sequence[dict], path: Path) -> None:
    """Get every answer first, then every mark, so a local model is loaded once, not per question."""
    pins = dict(args.pin)

    def call(model: str, prompt: str, schema: dict[str, Any]) -> Reply:
        return ask(model, prompt, schema, pins.get(model))

    done = read_records(path)
    saved = {(r["model"], r["query"]): r for r in latest(done)}
    todo = pending(answer_inputs.cases(questions), args.model, done, args.judge)
    answered = []
    for number, (case, model) in enumerate(todo, 1):
        record = saved.get((model, case.question["query"]))
        if record is None or record["error"]:
            record = _answered(case, model, args.judge, call)
            append_record(path, record)  # before judging: a paid answer is never lost
            _progress("answer", number, len(todo), record)
        answered.append((case, record))
    unmarked = [(case, r) for case, r in answered if _unmarked(r, args.judge)]
    for number, (case, record) in enumerate(unmarked, 1):
        record = _judged(case, record, args.judge, call)
        append_record(path, record)
        _progress("mark", number, len(unmarked), record)


def _progress(step: str, number: int, total: int, record: Record) -> None:
    failure = record["error"] or record.get("judge_error") or "ok"
    sys.stdout.write(
        f"{step} {number}/{total} {record['model']} {record['group']}: {failure[:200]}\n"
    )
    sys.stdout.flush()


def _report(args: argparse.Namespace, questions: Sequence[dict], folder: Path) -> None:
    """Write the table and the review sheet for the models and questions asked for."""
    queries = {question["query"] for question in questions}
    records = [
        # Another judge's marks are not mixed in: they count as not judged.
        {**r, "supported": None, "correct": None, "judge_cost": None}
        if _unmarked(r, args.judge)
        else r
        for r in latest(read_records(folder / "records.jsonl"))
        if r["model"] in args.model and r["query"] in queries
    ]
    scores = table(summarise(records))
    sheet = write_report(folder, scores, review_sheet(records))
    sys.stdout.write(f"{scores}\nwritten to {folder}, review sheet {sheet.name}\n")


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
    for name in (*args.model, args.judge):
        if not name.startswith(PREFIXES):
            sys.exit(f"{name}: a model id must start with ollama/ or openrouter/")
        # Ollama runs a cloud tag on its own servers, without the privacy setting.
        tag = name.rpartition(":")[2].lower()
        if name.startswith("ollama/") and ":" in name and tag.endswith("cloud"):
            sys.exit(f"{name}: an Ollama cloud model would send book text off this machine")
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
    questions = answer_inputs.questions(args.limit)
    if not args.report_only:
        _run(args, questions, folder / "records.jsonl")
    _report(args, questions, folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
