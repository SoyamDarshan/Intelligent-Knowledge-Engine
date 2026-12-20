"""Find small pieces by meaning and by keyword, then return the sections around them."""

from dataclasses import dataclass, replace

from app.services.bookstore.catalog import BookRecord, Catalog, StoredPiece
from app.services.bookstore.errors import BookNotFound, StoreUnavailable
from app.services.bookstore.index import BookIndex
from app.services.bookstore.ingest import check_model, no_book_message

CANDIDATES = 20
PER_BOOK = 2
MAX_LIMIT = 10
_RRF_K = 60


@dataclass(frozen=True)
class Passage:
    book: str
    year: int | None
    page: int
    page_end: int
    score: float
    text: str
    figure_page: int | None = None  # a figure on this page matched: look at the page itself
    figure: dict[str, object] | None = None  # that figure's record, when it has a version 4 one


def _flag(results: list[Passage], book: str, page: int, record: dict[str, object] | None) -> None:
    """Mark the passage already returned that covers a matching figure's page."""
    for number, passage in enumerate(results):
        if passage.book == book and passage.page <= page <= passage.page_end:
            if passage.figure_page is None:
                results[number] = replace(passage, figure_page=page, figure=record)
            return


def fuse(rankings: list[list[int]]) -> list[tuple[int, float]]:
    """Reciprocal rank fusion, best first."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (_RRF_K + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))


def _around_hit(section: list[StoredPiece], hit: int, cap: int) -> list[StoredPiece]:
    """The whole section if it fits, else the matching piece and its nearest neighbours."""
    if sum(len(p.text) for p in section) <= cap:
        return section
    first = last = next(i for i, p in enumerate(section) if p.id == hit)
    used = len(section[first].text)
    grew = True
    while grew:
        grew = False
        for index in (last + 1, first - 1):
            outside = index > last or index < first
            if outside and 0 <= index < len(section) and used + len(section[index].text) <= cap:
                used += len(section[index].text)
                first, last = min(first, index), max(last, index)
                grew = True
    return section[first : last + 1]


class Searcher:
    def __init__(
        self, catalog: Catalog, index: BookIndex, section_chars: int, result_chars: int
    ) -> None:
        self._catalog = catalog
        self._index = index
        self._section_chars = section_chars
        self._result_chars = result_chars

    def search(
        self,
        query: str,
        limit: int = 5,
        book: str | None = None,
        around: int = 0,
        mode: str = "hybrid",
    ) -> list[Passage]:
        books = {record.id: record for record in self._catalog.books()}
        if not any(record.passages for record in books.values()) or not self._index.exists():
            raise StoreUnavailable("no books are loaded; run ingest first")
        wanted = None
        if book is not None:
            wanted = [i for i, record in books.items() if book.lower() in record.name.lower()]
            if not wanted:
                raise BookNotFound(no_book_message(self._catalog, book))
        check_model(self._catalog, self._index)
        nearest = [i for i, _ in self._index.search(query, CANDIDATES, wanted)]
        if not nearest:  # nothing is close in meaning: shared common words are not a match
            return []
        rankings = [nearest]
        if mode == "hybrid":
            rankings.append(self._catalog.keyword_search(query, CANDIDATES, wanted))
        return self._collect(fuse(rankings), books, min(limit, MAX_LIMIT), around, book is None)

    def _collect(
        self,
        ranked: list[tuple[int, float]],
        books: dict[int, BookRecord],
        limit: int,
        around: int,
        diversify: bool,
    ) -> list[Passage]:
        results: list[Passage] = []
        covered: set[int] = set()
        per_book: dict[int, int] = {}
        used = 0
        for piece_id, score in ranked:
            if len(results) >= limit:
                break
            hit = self._catalog.piece(piece_id)
            if hit is None or hit.id in covered:
                continue
            figure_page = hit.page if hit.is_figure else None
            record = self._figure(books[hit.book_id], figure_page)
            chosen = self._passage_pieces(hit)
            if chosen and around:
                chosen = self._catalog.span(
                    hit.book_id, chosen[0].position - around, chosen[-1].position + around
                )
            chosen = [p for p in chosen if p.id not in covered]
            if figure_page is not None and not chosen:
                _flag(results, books[hit.book_id].name, figure_page, record)
                continue
            if diversify and per_book.get(hit.book_id, 0) >= PER_BOOK:
                continue
            text = "\n".join(p.text for p in chosen)
            if results and used + len(text) > self._result_chars:
                break
            used += len(text)
            covered.update(p.id for p in chosen)
            per_book[hit.book_id] = per_book.get(hit.book_id, 0) + 1
            book = books[hit.book_id]
            first, last = chosen[0].page, chosen[-1].page
            if figure_page is not None:
                first, last = min(first, figure_page), max(last, figure_page)
            results.append(
                Passage(
                    book.name, book.year, first, last, round(score, 5), text, figure_page, record
                )
            )
        return results

    def _figure(self, book: BookRecord, page: int | None) -> dict[str, object] | None:
        """The figure's version 4 record, if it has one: pointing text, picture and label."""
        if page is None:
            return None
        found = self._catalog.figures.view(book.name, book.id, page, self._catalog.data_dir)
        return found if found and "pointing_text" in found else None

    def _passage_pieces(self, hit: StoredPiece) -> list[StoredPiece]:
        """The book's own text for a match; a figure description is never returned."""
        if not hit.is_figure:
            section = self._catalog.section(hit.book_id, hit.section)
            return _around_hit(section, hit.id, self._section_chars)
        on_page = self._catalog.text_on_page(hit.book_id, hit.page)
        return _around_hit(on_page, on_page[0].id, self._section_chars) if on_page else []
