"""Read a book file into page texts, bookmarks, printed page labels and a publication year."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

SUFFIXES = (".pdf", ".txt", ".md")

_COPYRIGHT = re.compile(r"(?:©|\(c\)|copyright)\D{0,40}?((?:19|20)\d{2})", re.IGNORECASE)
_IN_NAME = re.compile(r"\(((?:19|20)\d{2})\)")
_LIGATURES = str.maketrans(
    {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "\u00ad": "", "\x00": ""}
)


@dataclass(frozen=True)
class Book:
    pages: list[str]
    year: int | None
    section_starts: list[int] = field(default_factory=list)  # 1-based bookmarked pages
    headings: list[str] = field(default_factory=list)  # per page, "Chapter > Section"
    labels: list[str] = field(default_factory=list)  # per page, the printed number if known


def read_book(path: Path) -> Book:
    if path.suffix.lower() != ".pdf":
        text = path.read_text(encoding="utf-8", errors="replace")
        return Book([_clean_characters(text)], publication_year(path.stem, [text]))
    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    with pymupdf.open(path) as document:  # type: ignore[no-untyped-call]
        if document.needs_pass:
            raise ValueError("the PDF is password protected")
        pages = [_clean_characters(str(page.get_text())) for page in document]
        labels = [page.get_label() or "" for page in document]
        outline = [(level, title, page) for level, title, page in document.get_toc() if page > 0]
    return Book(
        pages,
        publication_year(path.stem, pages),
        sorted({page for _, _, page in outline}),
        heading_paths(outline, len(pages)),
        labels,
    )


def _clean_characters(text: str) -> str:
    """Spell out ligatures and drop what SQLite and JSON cannot carry."""
    return text.translate(_LIGATURES).encode("utf-8", errors="ignore").decode("utf-8")


def heading_paths(outline: list[tuple[int, str, int]], page_count: int) -> list[str]:
    """The bookmark trail in force on each page; where a page has several, the last one."""
    trail: dict[int, str] = {}
    paths = []
    entries = sorted(outline, key=lambda entry: entry[2])  # stable: keeps the book's order
    index = 0
    for page in range(1, page_count + 1):
        while index < len(entries) and entries[index][2] <= page:
            level, title, _ = entries[index]
            trail = {depth: name for depth, name in trail.items() if depth < level}
            trail[level] = " ".join(title.split())
            index += 1
        paths.append(" > ".join(trail[depth] for depth in sorted(trail)))
    return paths


def publication_year(name: str, pages: list[str]) -> int | None:
    """The latest copyright year in the front matter, else a year in the file name."""
    years = [int(y) for page in pages[:10] for y in _COPYRIGHT.findall(page)]
    if years:
        return max(years)
    match = _IN_NAME.search(name)
    return int(match.group(1)) if match else None
