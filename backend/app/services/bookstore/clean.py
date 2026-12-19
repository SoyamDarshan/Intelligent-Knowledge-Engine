"""Remove what repeats on every page and skip contents and index pages. Standard library only."""

import re
from collections import Counter

_EDGE_LINES = 2
_PAGE_NUMBER = re.compile(r"^\s*(?:page\s+)?(?:\d{1,4}|[ivxlc]{1,7})\s*$", re.IGNORECASE)
_HEADING = re.compile(r"^\s*(?:table of contents|contents|index)\s*$", re.IGNORECASE)
_LEADER = re.compile(r"(?:\.\s?){4,}\s*\d+\s*$")
_INDEX_ENTRY = re.compile(r",\s*\d+(?:\s*[-–]\s*\d+)?(?:,\s*\d+(?:\s*[-–]\s*\d+)?)*\s*$")


def _shape(line: str) -> str:
    """A running header differs only in its page number from page to page."""
    return re.sub(r"\d+", "#", " ".join(line.split())).lower()


def _edges(lines: list[str]) -> set[int]:
    filled = [i for i, line in enumerate(lines) if line.strip()]
    return set(filled[:_EDGE_LINES] + filled[-_EDGE_LINES:])


def strip_running_lines(pages: list[str]) -> list[str]:
    """Drop page numbers, and top or bottom lines that recur on many pages."""
    split = [page.splitlines() for page in pages]
    counts: Counter[str] = Counter()
    for lines in split:
        counts.update({_shape(lines[i]) for i in _edges(lines)})
    # Chapter headers recur only within their chapter, so the bar is low but not tiny.
    threshold = max(4, min(len(pages) // 20, 10))
    out = []
    for lines in split:
        edges = _edges(lines)
        kept = [
            line
            for i, line in enumerate(lines)
            if not (i in edges and (_PAGE_NUMBER.match(line) or counts[_shape(line)] >= threshold))
        ]
        out.append("\n".join(kept).strip())
    return out


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")


def is_garbled(text: str) -> bool:
    """True when a PDF's fonts carry no letters, so extraction yields control codes."""
    visible = len("".join(text.split()))
    return len(_CONTROL.findall(text)) > 0.1 * max(visible, 1)


def is_listing_page(text: str, position: float) -> bool:
    """True for a contents or index page. ``position`` is 0.0 at the front, 1.0 at the back."""
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) < 5:
        return False
    leaders = sum(1 for line in lines if _LEADER.search(line))
    if leaders / len(lines) > 0.4:
        return True
    entries = sum(1 for line in lines if _INDEX_ENTRY.search(line))
    if position > 0.8 and entries / len(lines) > 0.5:
        return True
    headed = any(_HEADING.match(line) for line in lines[:3])
    numbered = sum(1 for line in lines if re.search(r"\d\s*$", line))
    return headed and numbered / len(lines) > 0.4
