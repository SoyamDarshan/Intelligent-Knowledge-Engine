"""Describe every figure page once, or redo chosen pages, and make the descriptions searchable."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from app.services.bookstore.catalog import BookRecord, Catalog
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.extract import Book, read_book
from app.services.bookstore.figures.answer import DESCRIBED, FAILED, NO_FIGURE_STATUS, judge
from app.services.bookstore.figures.build import Source, build_dossier
from app.services.bookstore.figures.describe import Describer
from app.services.bookstore.figures.pages import SEARCH_DPI, figure_pages, figure_png
from app.services.bookstore.figures.prompts import NEEDS_TEXT, RECORDS
from app.services.bookstore.figures.records import FigureRow, Provenance, search_text
from app.services.bookstore.figures.text.context import PageText, collect
from app.services.bookstore.index import BookIndex
from app.services.bookstore.ingest import check_model, short_title


@dataclass
class FigureReport:
    described: int = 0
    no_figure: int = 0
    failed: list[dict[str, str]] = field(default_factory=list)
    # PDFs whose file is gone, so their pages cannot be looked at.
    missing_files: list[str] = field(default_factory=list)
    backfilled: int = 0  # legacy figure records written this run, with no model call
    redone: int = 0  # pages looked at again because the caller chose them


@dataclass(frozen=True)
class Redo:
    """Which pages to look at again. Any one field is enough; the rest add to it."""

    pages: tuple[int, ...] = ()  # these PDF pages (needs one book)
    older_prompt: bool = False  # described with a prompt version other than the current one
    no_figure: bool = False  # judged to hold no figure

    @property
    def chosen(self) -> bool:
        return bool(self.pages or self.older_prompt or self.no_figure)


def _fallback_note(context: PageText | None, made_with: Provenance) -> str:
    """Why a page was described with a version other than the one asked for."""
    if context is not None and context.usable:
        return f"the text version said no picture; described with {made_with.prompt_version}"
    words = context.usable_words if context else 0
    return f"no usable page text ({words} words): described with {made_with.prompt_version}"


class FigureLoader:
    def __init__(
        self,
        catalog: Catalog,
        index: BookIndex,
        describer: Describer,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._catalog = catalog
        self._records = catalog.figures
        self._index = index
        self._describer = describer
        self._progress = progress
        self._made_with = Provenance(describer.model, describer.prompt_version, SEARCH_DPI)
        self._text: Book | None = None  # the open book's page texts, for a version that wants them

    def run(self, books: list[BookRecord] | None = None, redo: Redo | None = None) -> FigureReport:
        check_model(self._catalog, self._index)
        self._index.ensure()
        report = FigureReport(backfilled=self._records.backfill())
        for book in books if books is not None else self._catalog.books():
            path = Path(book.path)
            if path.suffix.lower() != ".pdf" or not book.passages:
                continue
            if not path.is_file():
                report.missing_files.append(book.name)
                continue
            self._book(book, path, report, redo or Redo())
        return report

    def _todo(self, book: BookRecord, path: Path, redo: Redo) -> list[int]:
        if redo.chosen:
            older = self._describer.prompt_version if redo.older_prompt else None
            chosen = self._records.pages_to_redo(book.id, older, redo.no_figure)
            return sorted({*redo.pages, *chosen})
        seen = self._catalog.figure_pages_seen(book.id)
        waiting = {row.page for row in self._records.pending(book.id)}
        return [page for page in figure_pages(path) if page not in seen and page not in waiting]

    def _book(self, book: BookRecord, path: Path, report: FigureReport, redo: Redo) -> None:
        for row in self._records.pending(book.id):  # described earlier, embedding failed
            self._progress(f"{book.name}: page {row.page} (embedding a saved description)")
            self._embed(book, row)
            report.described += 1
        todo = self._todo(book, path, redo)
        wants_text = self._describer.prompt_version in (*NEEDS_TEXT, *RECORDS)
        self._text = read_book(path) if todo and wants_text else None
        for number, page in enumerate(todo, start=1):
            self._progress(f"{book.name}: page {page} ({number}/{len(todo)})")
            try:
                self._page(book, path, page, report)
                report.redone += 1 if redo.chosen else 0
            except StoreUnavailable:
                raise  # every later page would fail the same way
            except Exception as error:  # one bad page must not stop the run
                message = f"{type(error).__name__}: {error}"
                self._records.fail(book.id, page, message, self._made_with)
                report.failed.append({"file": str(path), "page": str(page), "error": message})

    def _context(self, page: int) -> PageText | None:
        return collect(self._text.pages, self._text.labels, page) if self._text else None

    def _provenance(self, context: PageText | None) -> Provenance:
        """What made the description just written: the version that wrote it and the text given."""
        made_with = replace(self._made_with, prompt_version=self._describer.used_version)
        if context is None:
            return made_with
        return replace(made_with, given_text=context.text or None, text_source=context.source())

    def _record(self, book: BookRecord, path: Path, page: int, report: FigureReport) -> None:
        """A version 4 record: pointing text and picture from the PDF, a label from the model."""
        if self._text is None:
            raise ValueError("the book's text was not read")
        source = Source(path, self._text, self._catalog.data_dir, f"figures/{book.id}")
        dossier = build_dossier(self._describer, source, page)
        if dossier.label.status == FAILED:
            self._records.fail(book.id, page, dossier.label.reason, self._made_with)
            report.failed.append(
                {"file": str(path), "page": str(page), "error": dossier.label.reason}
            )
            return
        old = self._records.get(book.id, page)
        if old is not None and old.piece_id is not None:
            self._index.delete_points([old.piece_id])
        self._records.drop_page(book.id, page)
        record = self._records.save_dossier(book.id, page, dossier)
        if dossier.label.status == NO_FIGURE_STATUS:
            self._records.finish(record, None)
            report.no_figure += 1
            return
        row = FigureRow(record, page, DESCRIBED, None, None, None, None, dossier.search_text())
        self._embed(book, row)
        report.described += 1

    def _page(self, book: BookRecord, path: Path, page: int, report: FigureReport) -> None:
        if self._describer.prompt_version in RECORDS:
            self._record(book, path, page, report)
            return
        context = self._context(page)
        verdict = judge(self._describer.describe(figure_png(path, page), context))
        made_with = self._provenance(context)
        if verdict.status != FAILED and made_with.prompt_version != self._describer.prompt_version:
            verdict = replace(verdict, reason=_fallback_note(context, made_with))
        if verdict.status == FAILED:
            # An old description stays until a good answer replaces it.
            self._records.fail(book.id, page, verdict.reason, made_with)
            report.failed.append({"file": str(path), "page": str(page), "error": verdict.reason})
            return
        old = self._records.get(book.id, page)
        if old is not None and old.piece_id is not None:
            self._index.delete_points([old.piece_id])  # Qdrant first: a gap there heals on ingest
        self._records.drop_page(book.id, page)
        record = self._records.save(book.id, page, verdict, made_with)
        if verdict.status == NO_FIGURE_STATUS:
            self._records.finish(record, None)
            report.no_figure += 1
            return
        self._embed(
            book,
            FigureRow(record, page, verdict.status, None, None, verdict.visual, verdict.labels),
        )
        report.described += 1

    def _embed(self, book: BookRecord, row: FigureRow) -> None:
        text = row.search_text or search_text(row.visual or "", row.labels or None)
        vector = self._index.embed(short_title(book.name), [text])[0]
        piece = self._records.finish(row.id, vector)
        if piece is not None:
            self._index.add(book.id, [piece], [vector])  # if lost, ingest restores it
