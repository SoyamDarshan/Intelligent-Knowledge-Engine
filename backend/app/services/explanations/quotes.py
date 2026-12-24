"""Check that each footnote quote stands on the pages it cites."""

import re
import unicodedata
from dataclasses import dataclass

from app.services.bookstore.catalog import BookRecord, Catalog

_DEFINITION = re.compile(r"\[\^(?P<label>[^\]\s]+)\]:(?P<rest>.*)")
_REFERENCE = re.compile(r"\[\^([^\]\s]+)\]")
_CITATION = re.compile(
    r" \*(?P<book>.*?)\*, PDF "
    r"(?P<pages>page (?P<page>[0-9]+)|pages (?P<first>[0-9]+)-(?P<last>[0-9]+))"
    r': "(?P<quote>.*)" *'
)
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
_CUT = re.compile(r"\.{3,}")
_STRAIGHT = str.maketrans("\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f", "''''\"\"\"\"")
_DROPPED = frozenset("-\u00ad\u2010\u2011")


@dataclass(frozen=True)
class Problem:
    note: str
    problem: str


@dataclass(frozen=True)
class Report:
    checked: int
    problems: tuple[Problem, ...]


@dataclass(frozen=True)
class _Citation:
    book: str
    first: str  # page numbers as cited
    last: str
    cited: str
    parts: list[str]


def check_quotes(text: str, catalog: Catalog) -> Report:
    books = catalog.books()
    checked = 0
    problems: list[Problem] = []
    for label, definitions in _notes(text).items():
        if not definitions:
            problems.append(Problem(label, "no definition"))
            continue
        checked += 1
        fault = _fault(definitions[0], books, catalog)
        if fault:
            problems.append(Problem(label, fault))
        if len(definitions) > 1:
            problems.append(Problem(label, "defined twice"))
    return Report(checked, tuple(problems))


def _notes(text: str) -> dict[str, list[str]]:
    """Every label in order of first appearance, with what follows each of its definitions."""
    notes: dict[str, list[str]] = {}
    for line in _outside_fences(text):
        definition = _DEFINITION.match(line)
        if definition:
            notes.setdefault(definition["label"], []).append(definition["rest"])
            continue
        for label in _REFERENCE.findall(_INLINE_CODE.sub(" ", line)):
            notes.setdefault(label, [])
    return notes


def _outside_fences(text: str) -> list[str]:
    kept: list[str] = []
    fence = ""
    for line in text.splitlines():
        mark = _FENCE.match(line)
        if fence:
            if mark and mark[1].startswith(fence) and not line[mark.end() :].strip(" "):
                fence = ""
        elif mark:
            fence = mark[1]
        else:
            kept.append(line)
    return kept


def _fault(rest: str, books: list[BookRecord], catalog: Catalog) -> str | None:
    """The first fault of a definition: shape, book, pages, quote."""
    citation = _parse(rest)
    if citation is None:
        return "unknown shape"
    matches = _matching(citation.book, books)
    if not matches:
        return f"no such book: {citation.book}"
    if len(matches) > 1:
        return f"several books match: {'; '.join(sorted(book.name for book in matches))}"
    pages = _page_range(citation, matches[0].pages)
    if pages is None:
        return f"no such pages: {citation.cited}"
    if not _stands_in(citation.parts, _page_text(catalog, matches[0].id, pages)):
        return "quote not found on the cited pages"
    return None


def _parse(rest: str) -> _Citation | None:
    found = _CITATION.fullmatch(rest)
    if not found or not found["book"]:
        return None
    cut = _CUT.split(unicodedata.normalize("NFKC", found["quote"]))
    parts = [part for part in map(_comparable, cut) if part]
    if not parts:
        return None
    first = found["page"] or found["first"]
    last = found["page"] or found["last"]
    return _Citation(found["book"], first, last, found["pages"].split(" ", 1)[1], parts)


def _name_key(name: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", name).lower() if c.isalnum())


def _matching(cited: str, books: list[BookRecord]) -> list[BookRecord]:
    """The books of an equal name, else those whose name holds the cited one."""
    key = _name_key(cited)
    if not key:
        return []
    equal = [book for book in books if _name_key(book.name) == key]
    return equal or [book for book in books if key in _name_key(book.name)]


def _page_range(citation: _Citation, total: int) -> range | None:
    # Compared by length first: int() refuses a number of thousands of digits.
    width = len(str(total))
    if any(len(number.lstrip("0")) > width for number in (citation.first, citation.last)):
        return None
    first, last = int(citation.first.lstrip("0") or "0"), int(citation.last.lstrip("0") or "0")
    if not 1 <= first <= last <= total:
        return None
    return range(first, last + 1)


def _page_text(catalog: Catalog, book_id: int, pages: range) -> str:
    """The text of the pieces that start on the pages, ready to compare."""
    texts = [
        piece.text
        for page in pages
        for piece in catalog.text_on_page(book_id, page)
        if piece.page == page
    ]
    return _comparable("\n".join(texts))


def _comparable(text: str) -> str:
    straight = unicodedata.normalize("NFKC", text).translate(_STRAIGHT)
    return "".join(c for c in straight if not c.isspace() and c not in _DROPPED)


def _stands_in(parts: list[str], text: str) -> bool:
    """Whether the parts are found one after the other."""
    start = 0
    for part in parts:
        found = text.find(part, start)
        if found < 0:
            return False
        start = found + len(part)
    return True
