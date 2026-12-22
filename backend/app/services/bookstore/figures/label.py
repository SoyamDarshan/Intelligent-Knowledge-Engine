"""Read the version 4 answer: a short label for finding the page, never evidence.

The label is the model's, and the only thing the model is asked for: how many pictures, what
kind, the figure number and the words printed on the pictures. It is marked everywhere it is
shown (``NOTE``), and it is not a description of what a picture shows.
"""

import re
from dataclasses import dataclass

from app.services.bookstore.figures.answer import DESCRIBED, FAILED, NO_FIGURE_STATUS
from app.services.bookstore.figures.prompts import NO_FIGURE

NOTE = "label for finding the page, not evidence"
KINDS = (
    "diagram",
    "drawing sequence",
    "drawing",
    "painting",
    "photograph",
    "chart",
    "screenshot",
    "storyboard",
    "table",
)
_FIELD = re.compile(r"^\s*(PICTURES|KIND|NUMBER|PRINTED):[ \t]*(.*)$", re.M | re.I)
_NOTHING = frozenset({"", "none", "none.", "n/a", "-"})
PRINTED_CAP = 600


@dataclass(frozen=True)
class Label:
    status: str
    reason: str = ""
    count: int | None = None
    kinds: str = ""
    number: str = ""
    printed: str = ""

    def text(self) -> str:
        """The label as one line of text, for the search text and for display."""
        parts = []
        if self.count is not None:
            parts.append(f"{self.count} picture{'s' if self.count != 1 else ''}")
        if self.kinds:
            parts.append(self.kinds)
        if self.number:
            parts.append(self.number)
        if self.printed:
            parts.append(f"printed: {self.printed}")
        return "; ".join(parts)


def _value(fields: dict[str, str], key: str) -> str:
    value = " ".join(fields.get(key, "").split())
    return "" if value.lower() in _NOTHING else value


def judge_label(answer: str) -> Label:
    """Described, no figure (the exact word NONE), or failed with a reason."""
    text = answer.strip()
    if text == NO_FIGURE:
        return Label(NO_FIGURE_STATUS, reason="the model answered NONE")
    fields = {m.group(1).upper(): m.group(2) for m in _FIELD.finditer(text)}
    if not fields:
        return Label(FAILED, reason=f"the answer is not a label: {text[:80]!r}")
    digits = re.search(r"\d+", fields.get("PICTURES", ""))
    kinds = [kind for kind in KINDS if kind in _value(fields, "KIND").lower()]
    if "drawing sequence" in kinds and "drawing" in kinds:
        kinds.remove("drawing")  # the longer word contains the shorter one
    return Label(
        DESCRIBED,
        count=int(digits.group()) if digits else None,
        kinds=", ".join(kinds),
        number=_value(fields, "NUMBER"),
        printed=_value(fields, "PRINTED")[:PRINTED_CAP],
    )
