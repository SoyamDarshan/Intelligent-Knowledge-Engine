"""Turn the model's answer into a verdict and into the separate fields of a figure record."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.services.bookstore.figures.prompts import NO_FIGURE

DESCRIBED, NO_FIGURE_STATUS, FAILED = "described", "no_figure", "failed"

_ITEM = re.compile(r"^\s*\d+[.)]\s*KIND:", re.M | re.I)
_FIRST = re.compile(r"\s*1[.)]")
_FIELD = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(KIND|SEEN|BOOK SAYS|PRINTED|CAPTION|NEARBY):[ \t]*", re.M | re.I
)
_NOTHING = frozenset({"", "none", "none.", "n/a", "-"})


@dataclass(frozen=True)
class Verdict:
    status: str
    reason: str = ""
    text: str = ""  # what is embedded and searched: the picture as seen, with its printed words
    visual: str = ""
    labels: str = ""
    caption: str = ""
    context: str = ""


def _repeats(item: dict[str, str], earlier: list[dict[str, str]]) -> bool:
    """The model sometimes lists one picture twice, or says "same as above"."""
    seen = item.get("SEEN", "").casefold()
    return seen.startswith(("same as", "identical", "same layout")) or any(
        seen == other.get("SEEN", "").casefold() for other in earlier
    )


def _items(answer: str) -> list[dict[str, str]]:
    """The numbered items of a version 2 answer, each as field name -> text."""
    starts = [m.start() for m in _ITEM.finditer(answer)]
    if not starts:
        return []
    items: list[dict[str, str]] = []
    for begin, end in zip(starts, [*starts[1:], len(answer)], strict=True):
        part = answer[begin:end]
        marks = list(_FIELD.finditer(part))
        item = {}
        for mark, after in zip(marks, [*(m.start() for m in marks[1:]), len(part)], strict=True):
            value = " ".join(part[mark.end() : after].split())
            item[mark.group(1).upper()] = "" if value.lower() in _NOTHING else value
        if _FIRST.match(part) and items:
            items = []  # the numbering started again: a revised answer replaces the first
        if not _repeats(item, items):
            items.append(item)
    return items


def _join(items: list[dict[str, str]], build: Callable[[dict[str, str]], str]) -> str:
    lines = []
    for number, item in enumerate(items, start=1):
        value = build(item)
        if value:
            lines.append(value if len(items) == 1 else f"{number}. {value}")
    return "\n".join(lines)


def _visual(item: dict[str, str]) -> str:
    """What is seen, then (version 3) what the book says, marked so it is not taken as seen."""
    seen = ": ".join(x for x in (item.get("KIND"), item.get("SEEN")) if x)
    said = item.get("BOOK SAYS")
    return f"{seen} [The book text says: {said}]" if said else seen


def _structured(items: list[dict[str, str]]) -> Verdict:
    visual = _join(items, _visual)
    labels = _join(items, lambda i: i.get("PRINTED", ""))
    text = visual + (f"\nPrinted on the picture: {labels}" if labels else "")
    return Verdict(
        DESCRIBED,
        text=text,
        visual=visual,
        labels=labels,
        caption=_join(items, lambda i: i.get("CAPTION", "")),
        context=_join(items, lambda i: i.get("BOOK SAYS") or i.get("NEARBY", "")),
    )


def judge(answer: str) -> Verdict:
    """Described, no figure, or failed. Only the exact word NONE means no figure.

    An answer that merely starts with the word, or contains it in capitals, is neither stored
    as a description nor counted as no figure: it fails, with the reason, and is retried.
    """
    text = answer.strip()
    if text == NO_FIGURE:
        return Verdict(NO_FIGURE_STATUS, reason="the model answered NONE")
    items = _items(text)
    if items:
        return _structured(items)
    first = text.split(None, 1)[0].strip(".,:;!*").upper() if text else ""
    if first == NO_FIGURE or re.search(rf"\b{NO_FIGURE}\b", text):
        return Verdict(FAILED, reason=f"the answer mentions {NO_FIGURE} but is not exactly it")
    if not text:
        return Verdict(FAILED, reason="the model gave no answer")
    return Verdict(DESCRIBED, text=text, visual=text)  # an answer in the old free form
