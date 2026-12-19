"""Score search results against the eval questions. No I/O, so it is unit tested."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any

Question = Mapping[str, Any]
Results = Sequence[Mapping[str, Any]]  # the `search` output: book, page, page_end, ...


def rank(question: Question, results: Results) -> int:
    """Position (from 1) of the first result that answers the question, or 0."""
    for position, result in enumerate(results, start=1):
        if not any(name.lower() in result["book"].lower() for name in question["books"]):
            continue
        pages = question.get("pages")
        if pages is None or (result["page"] <= pages[1] and result["page_end"] >= pages[0]):
            return position
    return 0


def evaluate(questions: Sequence[Question], search: Callable[[str], Results]) -> dict[str, Any]:
    """Metrics per group, and each question's outcome so two runs can be compared.

    An outcome is the rank of the right result (0 = missed). For an unrelated question it is
    1 when nothing came back, which is the right answer, else 0.
    """
    outcomes: dict[str, int] = {}
    groups: dict[str, list[int]] = {}
    for question in questions:
        results = search(question["query"])
        outcome = rank(question, results) if question["books"] else int(not results)
        outcomes[question["query"]] = outcome
        groups.setdefault(question["group"], []).append(outcome)
    metrics: dict[str, float] = {}
    for name, values in groups.items():
        if name == "unrelated":
            metrics["unrelated returned nothing"] = sum(values) / len(values)
            continue
        metrics[f"{name} hit@1"] = sum(v == 1 for v in values) / len(values)
        metrics[f"{name} hit@5"] = sum(0 < v <= 5 for v in values) / len(values)
        metrics[f"{name} MRR@10"] = sum(1 / v for v in values if v) / len(values)
    return {"metrics": {k: round(v, 3) for k, v in metrics.items()}, "outcomes": outcomes}


def worse(before: Mapping[str, int], after: Mapping[str, int]) -> list[str]:
    """Questions that now rank lower, are newly missed, or newly return noise."""

    def value(outcome: int) -> float:
        return 1 / outcome if outcome else 0.0

    return [q for q, old in before.items() if q in after and value(after[q]) < value(old)]
