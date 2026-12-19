"""Markdown helpers for section-aware chunking. Standard library only.

Deliberately small: ATX headings (``#`` to ``######``), fenced code blocks, pipe tables and
sentences. Setext headings (underlined with ``===``), HTML blocks and nested fences are not
recognised.
"""

import re
from dataclasses import dataclass, field

_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(```+|~~~+)")
_GAP = re.compile(r"(?<=[.!?])\s+|\n(?=[ \t]*(?:[-*+]|\d+[.)])[ \t])")
_LIST_ITEM = re.compile(r"[ \t]*(?:[-*+]|\d+[.)])[ \t]")
_OPENERS = "\"'([“‘«"


@dataclass
class Section:
    """A heading and the lines under it. Ordinal 0 is the text before the first heading."""

    ordinal: int
    heading: str  # the heading path, for example "Guide > Install"
    lines: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Block:
    """A paragraph, or an atomic block (code fence or table) that must never be split."""

    text: str
    atomic: bool


def _closes_fence(line: str, opener: str) -> bool:
    stripped = line.strip()
    return (
        stripped.startswith(opener[0] * 3)
        and not stripped.strip(opener[0])
        and (len(stripped) >= len(opener))
    )


def split_sections(text: str) -> list[Section]:
    """Cut the text at its headings. Headings inside code fences are ordinary lines."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections = [Section(0, "")]
    path: list[tuple[int, str]] = []
    fence = ""
    for line in lines:
        opener = _FENCE.match(line)
        if fence:
            if _closes_fence(line, fence):
                fence = ""
        elif opener:
            fence = opener.group(1)
        heading = None if (fence or opener) else _HEADING.match(line)
        if heading is None:
            sections[-1].lines.append(line)
            continue
        level = len(heading.group(1))
        while path and path[-1][0] >= level:
            path.pop()
        path.append((level, heading.group(2)))
        sections.append(Section(len(sections), " > ".join(title for _, title in path)))
    return sections


def split_blocks(lines: list[str]) -> list[Block]:
    """Group lines into paragraphs, code fences and tables."""
    blocks: list[Block] = []
    paragraph: list[str] = []

    def flush() -> None:
        text = "\n".join(paragraph).strip()
        if text:
            blocks.append(Block(text, atomic=False))
        paragraph.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        opener = _FENCE.match(line)
        if opener:
            flush()
            end = i + 1
            while end < len(lines) and not _closes_fence(lines[end], opener.group(1)):
                end += 1
            blocks.append(Block("\n".join(lines[i : end + 1]), atomic=True))
            i = end + 1
        elif line.lstrip().startswith("|"):
            flush()
            end = i
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            blocks.append(Block("\n".join(lines[i:end]), atomic=True))
            i = end
        else:
            if line.strip():
                paragraph.append(line)
            else:
                flush()
            i += 1
    flush()
    return blocks


def _starts_sentence(text: str, gap: re.Match[str]) -> bool:
    following = text[gap.end() : gap.end() + 1]
    if following and (following.isupper() or following.isdigit() or following in _OPENERS):
        return True
    return "\n" in gap.group() and _LIST_ITEM.match(text, gap.end()) is not None


def split_sentences(text: str) -> list[tuple[str, str]]:
    """Split a paragraph into ``(gap, sentence)`` pairs; ``gap`` is the whitespace before it.

    A sentence ends at ``.``, ``!`` or ``?`` followed by whitespace and a capital letter, a
    digit or an opening quote or bracket. Lower-case follow-ons ("e.g. the") do not split, but
    a title such as "Dr. Smith" does. A new list item always starts a new piece.
    """
    pieces: list[tuple[str, str]] = []
    gap, start = "", 0
    for match in _GAP.finditer(text):
        if _starts_sentence(text, match):
            pieces.append((gap, text[start : match.start()]))
            gap, start = match.group(), match.end()
    pieces.append((gap, text[start:]))
    return [(g, s) for g, s in pieces if s.strip()]
