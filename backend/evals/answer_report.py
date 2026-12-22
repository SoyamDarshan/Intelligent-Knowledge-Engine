"""Scores per model and question group, and the sheet a person checks the marks on. No I/O."""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

Record = Mapping[str, Any]
Scores = dict[str, float | None]
Summary = dict[str, dict[str, Scores]]

_SCORED = ("section", "figure")  # the groups with reference pages
# Metric names in table order, with how each is printed.
_COLUMNS = {
    "n": "d",
    "correct": ".2f",
    "trusted": ".2f",
    "correct_when_retrieved": ".2f",
    "correct_when_missed": ".2f",
    "supported": ".2f",
    "quotes_found": ".2f",
    "refused": ".2f",
    "failed": ".2f",
    "judged": ".2f",
    "unjudged": ".2f",
    "seconds": ".1f",
    "cost": ".5f",
    "judge_cost": ".5f",
}


def summarise(records: Sequence[Record]) -> Summary:
    """Metrics keyed model, then group. A metric with nothing to count is None."""
    grouped: dict[str, dict[str, list[Record]]] = {}
    for record in records:
        grouped.setdefault(record["model"], {}).setdefault(record["group"], []).append(record)
    return {
        model: {group: _scores(group, members) for group, members in groups.items()}
        for model, groups in grouped.items()
    }


def _scores(group: str, records: Sequence[Record]) -> Scores:
    scored = records if group in _SCORED else []
    return {
        "n": len(records),
        "correct": _correct(scored),
        "trusted": _mean(_trusted(r) for r in scored),
        "correct_when_retrieved": _correct([r for r in scored if r["retrieved"] is True]),
        "correct_when_missed": _correct([r for r in scored if r["retrieved"] is False]),
        "supported": _mean(mark for r in records for mark in _supported(r)),
        "quotes_found": _mean(found for r in records for found in r["quotes"]),
        "refused": _mean(r["found"] is False for r in records if group == "unrelated"),
        "failed": _mean(_failed(r) for r in records),
        "judged": _mean(r["supported"] is not None for r in records if r["found"] is True),
        "unjudged": _mean(_unjudged(r) and group in _SCORED for r in records),
        "seconds": _mean(r["seconds"] for r in records if not r["error"]),
        "cost": _priced(records, "cost"),
        "judge_cost": _priced(records, "judge_cost"),
    }


def _correct(records: Sequence[Record]) -> float | None:
    """Share marked "yes". Failed and unjudged records stay in the count, as not correct."""
    return _mean(r["correct"] == "yes" and not _failed(r) for r in records)


def _priced(records: Sequence[Record], name: str) -> float | None:
    """The mean over the calls that had a price."""
    return _mean(r[name] for r in records if r.get(name) is not None)


def _trusted(record: Record) -> bool:
    """Right, and every claim backed by a quote that is there: usable without checking."""
    marks = record["supported"]
    if _failed(record) or record["correct"] != "yes" or marks is None:
        return False
    return all(record["quotes"]) and all(marks)


def _supported(record: Record) -> list[bool]:
    """Per judged claim: the quote was found and the judge accepted it."""
    if record["supported"] is None:
        return []
    return [found and ok for found, ok in zip(record["quotes"], record["supported"], strict=True)]


def _failed(record: Record) -> bool:
    return bool(record["error"]) or record["found"] is None


def _unjudged(record: Record) -> bool:
    return not _failed(record) and record["found"] is True and record["correct"] is None


def _mean(values: Iterable[float]) -> float | None:
    items = list(values)
    return sum(items) / len(items) if items else None


def table(summary: Summary) -> str:
    """The summary as a markdown table, "-" where there was nothing to count."""
    rows = [["model", "group", *_COLUMNS], ["---"] * (len(_COLUMNS) + 2)]
    for model, groups in summary.items():
        for group, scores in groups.items():
            cells = [_cell(scores[name], spec) for name, spec in _COLUMNS.items()]
            rows.append([model, group, *cells])
    return "\n".join(f"| {' | '.join(row)} |" for row in rows)


def _cell(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def review_sheet(records: Sequence[Record], count: int = 20) -> str:
    """Markdown entries for a person to check, the same ones whatever order the records are in.

    Only answers with reference pages and a correctness mark are sampled, not refusals. The judge's marks come
    after all entries, so they are not in view while a person writes their own.
    """
    marked = [
        r
        for r in records
        if r["group"] in _SCORED and r["found"] is True and r["correct"] is not None
    ]
    sample = list(enumerate(_sample(marked, count), 1))
    entries = [_entry(number, record) for number, record in sample]
    marks = [
        f"- {number}: correct={record['correct']}, supported={record['supported']}"
        for number, record in sample
    ]
    return "\n\n".join([*entries, "# Judge's marks", "\n".join(marks)])


def _sample(records: Sequence[Record], count: int) -> list[Record]:
    """An equal share per model, each share evenly spaced over that model's questions."""
    models: dict[str, list[Record]] = {}
    for record in sorted(records, key=lambda r: (r["model"], r["group"], r["query"])):
        models.setdefault(record["model"], []).append(record)
    shares = dict.fromkeys(models, 0)
    for _ in range(min(count, len(records))):
        # The next pick goes to the model with the fewest so far that still has records.
        model = min((m for m in models if shares[m] < len(models[m])), key=shares.__getitem__)
        shares[model] += 1
    return [
        items[position * len(items) // shares[model]]
        for model, items in models.items()
        for position in range(shares[model])
    ]


def _entry(number: int, record: Record) -> str:
    facts = "\n".join(
        f"- {name}: {record[name]}" for name in ("query", "retrieved", "found", "quotes")
    )
    blocks = {
        "Reference": record.get("reference", ""),
        "Key points": "\n".join(record.get("key", [])),
        "Answer": record["answer"],
        "Error": record["error"] or "",
    }
    body = "\n\n".join(f"{name}:\n\n{_indented(text)}" for name, text in blocks.items() if text)
    heading = f"## {number} — {record['model']} — {record['group']}"
    return f"{heading}\n\n{facts}\n\n{body}\n\nYour mark:"


def _indented(text: str) -> str:
    """Book or model text, indented so none of it can read as markdown or as another entry."""
    return "\n".join(f"    {line}" for line in text.splitlines())
