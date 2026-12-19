"""Describe every figure page once and make the descriptions searchable."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.services.bookstore.catalog import BookRecord, Catalog
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.describe import NO_FIGURE, Describer
from app.services.bookstore.figures.pages import figure_pages, page_png
from app.services.bookstore.index import BookIndex
from app.services.bookstore.ingest import check_model, short_title


@dataclass
class FigureReport:
    described: int = 0
    no_figure: int = 0
    failed: list[dict[str, str]] = field(default_factory=list)
    # PDFs whose file is gone, so their pages cannot be looked at.
    missing_files: list[str] = field(default_factory=list)


class FigureLoader:
    def __init__(
        self,
        catalog: Catalog,
        index: BookIndex,
        describer: Describer,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._catalog = catalog
        self._index = index
        self._describer = describer
        self._progress = progress

    def run(self, books: list[BookRecord] | None = None) -> FigureReport:
        check_model(self._catalog, self._index)
        self._index.ensure()
        report = FigureReport()
        for book in books if books is not None else self._catalog.books():
            path = Path(book.path)
            if path.suffix.lower() != ".pdf" or not book.passages:
                continue
            if not path.is_file():
                report.missing_files.append(book.name)
                continue
            self._book(book, path, report)
        return report

    def _book(self, book: BookRecord, path: Path, report: FigureReport) -> None:
        seen = self._catalog.figure_pages_seen(book.id)
        todo = [page for page in figure_pages(path) if page not in seen]
        for number, page in enumerate(todo, start=1):
            self._progress(f"{book.name}: page {page} ({number}/{len(todo)})")
            try:
                self._page(book, path, page, report)
            except StoreUnavailable:
                raise  # every later page would fail the same way
            except Exception as error:  # one bad page must not stop the run
                message = f"{type(error).__name__}: {error}"
                report.failed.append({"file": str(path), "page": str(page), "error": message})

    def _page(self, book: BookRecord, path: Path, page: int, report: FigureReport) -> None:
        text = self._describer.describe(page_png(path, page))
        if text.upper().startswith(NO_FIGURE):
            self._catalog.add_figure(book.id, page, None, None)
            report.no_figure += 1
            return
        vector = self._index.embed(short_title(book.name), [text])[0]
        piece = self._catalog.add_figure(book.id, page, text, vector)
        assert piece is not None  # noqa: S101 baseline
        self._index.add(book.id, [piece], [vector])  # if lost, ingest restores it
        report.described += 1
