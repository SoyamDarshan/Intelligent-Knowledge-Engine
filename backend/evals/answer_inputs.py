"""The questions to ask, each with its searched passages and the expected pages' text."""

import json
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.search import Passage, Searcher
from app.services.bookstore.vectors import VectorIndex
from evals.answer_keys import parse_keys
from evals.score import rank

HERE = Path(__file__).parent
SEARCH_LIMIT = 5  # what /api/chat passes on to the model


@dataclass(frozen=True)
class Case:
    question: dict
    passages: list[str]  # the book text alone: what quotes are checked against
    reference: str  # the text of the expected pages, "" when the question names none
    retrieved: bool | None  # search found the right pages; None for an unrelated question
    headings: tuple[str, ...] = ()  # one per passage, shown to the model above its text
    key: tuple[str, ...] = ()  # the points a correct answer contains, when the owner has a key

    def shown(self) -> list[str]:
        """The passages as the model reads them."""
        if not self.headings:
            return self.passages
        return [f"{h}\n{text}" for h, text in zip(self.headings, self.passages, strict=True)]


def questions(limit: int | None) -> list[dict]:
    """The eval questions; with a limit, the first ones of each group."""
    every = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    selected = []
    for question in every:
        counts[question["group"]] = counts.get(question["group"], 0) + 1
        if limit is None or counts[question["group"]] <= limit:
            selected.append(question)
    return selected


def cases(selected: Sequence[dict]) -> list[Case]:
    """Search once per question, so every model gets the same passages."""
    config = settings.books
    catalog = Catalog(config.data_dir / "books.db")
    searcher = Searcher(catalog, VectorIndex(config), config.section_chars, config.result_chars)
    try:
        # The references come first: a missing book stops the run before anything is searched.
        references = [_reference(catalog, question) for question in selected]
        keys = _keys(config.data_dir)
        return [
            replace(_case(searcher, q, ref), key=keys.get(q["query"], ()))
            for q, ref in zip(selected, references, strict=True)
        ]
    except StoreUnavailable as error:
        sys.exit(f"book store unavailable: {error}")
    finally:
        catalog.close()


def _keys(data_dir: Path) -> dict[str, tuple[str, ...]]:
    path = data_dir / "answer-eval" / "keys.md"
    return parse_keys(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _case(searcher: Searcher, question: dict, reference: str) -> Case:
    found = searcher.search(question["query"], SEARCH_LIMIT, mode="hybrid")
    retrieved = rank(question, [asdict(p) for p in found]) > 0 if question["books"] else None
    headings = tuple(_heading(p) for p in found)
    return Case(question, [p.text for p in found], reference, retrieved, headings)


def _heading(found: Passage) -> str:
    """A passage's heading, as the chat prompt words it."""
    pages = (
        f"PDF page {found.page}"
        if found.page == found.page_end
        else f"PDF pages {found.page}-{found.page_end}"
    )
    year = f" ({found.year})" if found.year and str(found.year) not in found.book else ""
    return f"{found.book}{year}, {pages}:"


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
