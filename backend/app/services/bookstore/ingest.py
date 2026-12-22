"""Load every book below some folders, skipping what is already loaded unchanged."""

import difflib
import hashlib
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path

from app.services.bookstore.catalog import BookRecord, Catalog
from app.services.bookstore.errors import BookNotFound, StoreUnavailable
from app.services.bookstore.extract import SUFFIXES, read_book
from app.services.bookstore.index import BookIndex
from app.services.bookstore.pieces import make_pieces


def short_title(name: str) -> str:
    """A file name without the bracketed noise that would be embedded with every piece."""
    return " ".join(re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", name).split()) or name


def check_model(catalog: Catalog, index: BookIndex) -> None:
    stored = catalog.claim_model(index.model)
    if stored != index.model:
        raise StoreUnavailable(
            f"the store was built with {stored}, not {index.model}; "
            "use that model, or delete the store and ingest again"
        )


def close_names(catalog: Catalog, name: str) -> list[str]:
    """Loaded book names that share a word with ``name`` or look like it, at most five."""
    words = [w for w in re.split(r"\W+", name.casefold()) if len(w) >= 3]
    names = [b.name for b in catalog.books()]
    shared = [n for n in names if any(w in n.casefold() for w in words)]
    alike = difflib.get_close_matches(name, names, n=5, cutoff=0.4)
    return list(dict.fromkeys([*alike, *shared]))[:5]


def no_book_message(catalog: Catalog, name: str) -> str:
    close = close_names(catalog, name)
    hint = f"close names: {'; '.join(close)}" if close else "see the books command for the names"
    return f"no book matches {name!r}; {hint}"


def find_book(catalog: Catalog, name: str) -> BookRecord:
    """The one book with this name (ignoring case) or this full path."""
    wanted = name.casefold()
    found = [b for b in catalog.books() if wanted in (b.name.casefold(), b.path.casefold())]
    if not found:
        raise BookNotFound(no_book_message(catalog, name))
    if len(found) > 1:
        paths = ", ".join(b.path for b in found)
        raise BookNotFound(f"several books are called {name!r}; give the full path: {paths}")
    return found[0]


@dataclass
class Report:
    loaded: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    without_text: list[str] = field(default_factory=list)
    failed: list[dict[str, str]] = field(default_factory=list)
    passages_added: int = 0
    # Loaded books whose file is gone. Only reported: an unplugged drive looks the same.
    missing_files: list[dict[str, str]] = field(default_factory=list)


def find_files(folders: Iterable[Path]) -> list[Path]:
    found: set[Path] = set()
    for folder in folders:
        if not folder.exists():
            raise FileNotFoundError(f"no such folder or file: {folder}")
        candidates = [folder] if folder.is_file() else folder.rglob("*")
        found.update(
            p.resolve() for p in candidates if p.is_file() and p.suffix.lower() in SUFFIXES
        )
    return sorted(found)


def _digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


class Ingestor:
    def __init__(
        self,
        catalog: Catalog,
        index: BookIndex,
        piece_chars: int,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._catalog = catalog
        self._index = index
        self._piece_chars = piece_chars
        self._progress = progress
        self._removed = False
        # Books whose figure records went with the old copy: name -> records lost.
        self.figure_records_dropped: dict[str, int] = {}

    def run(self, folders: Iterable[Path]) -> Report:
        files = find_files(folders)
        check_model(self._catalog, self._index)
        self._index.ensure()
        report = Report()
        for number, path in enumerate(files, start=1):
            self._progress(f"[{number}/{len(files)}] {path.name}")
            try:
                self._load(path, report)
            except StoreUnavailable:
                raise  # every later file would fail the same way
            except Exception as error:  # one bad file must not stop the run
                message = f"{type(error).__name__}: {error}"
                report.failed.append({"file": str(path), "error": message})
        self._compact_if_removed()
        report.missing_files = [
            {"book": b.name, "file": b.path}
            for b in self._catalog.books()
            if not Path(b.path).is_file()
        ]
        return report

    def _load(self, path: Path, report: Report) -> None:
        digest = _digest(path)
        known = self._catalog.book_by_path(str(path))
        twin = self._catalog.book_by_hash(digest)
        if known is None and twin is not None and Path(twin.path).exists():
            report.skipped.append(path.stem)  # the same file in a second place
            return
        if known is not None and known.hash == digest:
            if known.passages == 0:
                report.without_text.append(path.stem)
                return
            if self._index.count(known.id) == known.passages:
                report.skipped.append(path.stem)
                return
            ids, saved = self._catalog.saved_vectors(known.id)
            if len(ids) == known.passages:
                self._index.add(known.id, ids, saved)  # restored without embedding again
                report.skipped.append(path.stem)
                return
        book = read_book(path)
        pieces = make_pieces(
            book.pages, book.section_starts, self._piece_chars, book.headings, book.labels
        )
        self._forget(str(path))
        if known is None and twin is not None:
            self._forget(twin.path)  # the file moved
        book_id, ids = self._catalog.add(
            str(path), path.stem, digest, book.year, len(book.pages), pieces
        )
        if not pieces:
            report.without_text.append(path.stem)
            return
        try:
            vectors: list[list[float]] = []
            title = short_title(path.stem)
            for heading, group in groupby(pieces, key=lambda p: p.heading):
                trail = f"{title} > {heading}" if heading else title
                vectors += self._index.embed(trail, [p.text for p in group])
            self._index.add(book_id, ids, vectors)
            self._catalog.save_vectors(ids, vectors)
        except BaseException:
            self._catalog.remove(str(path))  # half a book must not look loaded
            raise
        report.loaded.append(path.stem)
        report.passages_added += len(pieces)

    def _forget(self, path: str) -> None:
        record = self._catalog.book_by_path(path)
        if record is not None:
            lost = self._catalog.figures.count(record.id)
            if lost:
                self.figure_records_dropped[record.name] = lost
                self._progress(f"{record.name}: {lost} figure records go with the old copy")
            self._index.delete_book(record.id)
            self._catalog.remove(path)
            self._removed = True

    def _compact_if_removed(self) -> None:
        if self._removed:
            self._catalog.compact()
            self._removed = False

    def remove(self, name: str) -> BookRecord:
        """Take a book out of the store. The file itself is not touched."""
        record = find_book(self._catalog, name)
        self._index.ensure()
        self._forget(record.path)
        self._compact_if_removed()
        return record

    def update(self, name: str, file: Path) -> tuple[Report, str | None]:
        """Load ``file`` in place of a book, which stays unless the new one is searchable."""
        old = find_book(self._catalog, name)
        if not file.is_file():
            raise FileNotFoundError(f"no such file: {file}")
        if file.suffix.lower() not in SUFFIXES:
            raise BookNotFound(f"not a PDF or text file: {file}")
        report = self.run([file])
        new = self._catalog.book_by_path(str(file.resolve()))
        if new is None:  # the same content may already be loaded from another path
            new = self._catalog.book_by_hash(_digest(file))
        if new is None or new.passages == 0 or new.id == old.id or report.failed:
            return report, None
        self._forget(old.path)
        self._compact_if_removed()
        report.missing_files = [m for m in report.missing_files if m["file"] != old.path]
        return report, old.name
