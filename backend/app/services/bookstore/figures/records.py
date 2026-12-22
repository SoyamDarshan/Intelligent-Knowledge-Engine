"""The ``figures`` table: one row per figure, or per page judged as a whole, with what made it.

Created on open (``CREATE TABLE IF NOT EXISTS``), so an old store gets it with no migration.
``pieces`` keeps the searchable text of a described row (see ``piece_id``); this table keeps the
separate fields. Now every row is page level: ``idx`` 0 and no box.
"""

import re
import sqlite3
from array import array
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.services.bookstore.figures import dossier as dossier_module
from app.services.bookstore.figures.answer import DESCRIBED, FAILED, NO_FIGURE_STATUS, Verdict

SCHEMA = """
CREATE TABLE IF NOT EXISTS figures (
    id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL, page INTEGER NOT NULL,
    idx INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
    bbox TEXT, crop_path TEXT, number TEXT, caption TEXT, labels TEXT, visual TEXT, context TEXT,
    refers_to TEXT, model TEXT, prompt_version TEXT, render_dpi INTEGER, made_at TEXT,
    piece_id INTEGER, given_text TEXT, text_source TEXT, label TEXT, flags TEXT, printed_page TEXT,
    crop_note TEXT, search_text TEXT, UNIQUE (book_id, page, idx));
CREATE TABLE IF NOT EXISTS figure_text (
    figure_id INTEGER NOT NULL, ord INTEGER NOT NULL, page INTEGER NOT NULL, kind TEXT NOT NULL,
    text TEXT NOT NULL, PRIMARY KEY (figure_id, ord));
"""
FIGURE_BASE = -1_000_000  # the same base as catalog.py: position = base - page
LEGACY_PROMPT = "v1"  # every description made before this table existed
LEGACY_DPI = 110
_NUMBER = re.compile(r"\b(?:Figure|Fig\.?)\s*([0-9][\w.\-]*)", re.I)
# Legacy rows come straight from the old tables; no model is called and nothing else changes.
_BACKFILL_DESCRIBED = (
    "INSERT INTO figures (book_id, page, idx, status, reason, visual, prompt_version, render_dpi,"
    " piece_id) SELECT book_id, page, 0, 'described', 'made before figure records', text, ?, ?, id"
    " FROM pieces p WHERE position < 0 AND NOT EXISTS (SELECT 1 FROM figures f"
    " WHERE f.book_id = p.book_id AND f.page = p.page AND f.idx = 0)"
)
_BACKFILL_NONE = (
    "INSERT INTO figures (book_id, page, idx, status, reason, prompt_version, render_dpi)"
    " SELECT book_id, page, 0, 'no_figure', 'made before figure records', ?, ? FROM figure_pages q"
    " WHERE NOT EXISTS (SELECT 1 FROM figures f WHERE f.book_id = q.book_id AND f.page = q.page"
    " AND f.idx = 0)"
)


_ADDED_COLUMNS = {
    "given_text": "ALTER TABLE figures ADD COLUMN given_text TEXT",
    "text_source": "ALTER TABLE figures ADD COLUMN text_source TEXT",
    "label": "ALTER TABLE figures ADD COLUMN label TEXT",
    "flags": "ALTER TABLE figures ADD COLUMN flags TEXT",
    "printed_page": "ALTER TABLE figures ADD COLUMN printed_page TEXT",
    "crop_note": "ALTER TABLE figures ADD COLUMN crop_note TEXT",
    "search_text": "ALTER TABLE figures ADD COLUMN search_text TEXT",
}
_COLUMNS = (
    "SELECT id, page, status, prompt_version, piece_id, visual, labels, search_text FROM figures "
)
_ONE_PAGE = _COLUMNS + "WHERE book_id = ? AND page = ? AND idx = 0"
_PENDING = (
    _COLUMNS + "WHERE book_id = ? AND status = 'described' AND piece_id IS NULL ORDER BY page"
)
_ALL_PAGES = _COLUMNS + "WHERE book_id = ? AND idx = 0 ORDER BY page"


@dataclass(frozen=True)
class Provenance:
    model: str
    prompt_version: str
    dpi: int
    given_text: str | None = None  # the book text the model was told (prompt v3)
    text_source: str | None = None  # JSON: which case applied, which pages, how much was usable


@dataclass(frozen=True)
class FigureRow:
    id: int
    page: int
    status: str
    prompt_version: str | None
    piece_id: int | None
    visual: str | None
    labels: str | None
    search_text: str | None = None  # version 4: the pointing text and label that are embedded


def search_text(visual: str, labels: str | None) -> str:
    """The text of a described figure's piece: what is seen, then what is printed on it."""
    return visual + (f"\nPrinted on the picture: {labels}" if labels else "")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class FigureRecords:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)
        have = {row[1] for row in db.execute("PRAGMA table_info(figures)")}
        for column, sql in _ADDED_COLUMNS.items():  # tables made before prompt v3
            if column not in have:
                db.execute(sql)

    def count(self, book_id: int) -> int:
        row = self._db.execute("SELECT COUNT(*) FROM figures WHERE book_id = ?", (book_id,))
        return int(row.fetchone()[0])

    def backfill(self) -> int:
        """One legacy row per old description and per page judged no figure; safe to repeat."""
        before = self._db.execute("SELECT COUNT(*) FROM figures").fetchone()[0]
        with self._db:
            self._db.execute(_BACKFILL_DESCRIBED, (LEGACY_PROMPT, LEGACY_DPI))
            self._db.execute(_BACKFILL_NONE, (LEGACY_PROMPT, LEGACY_DPI))
        return int(self._db.execute("SELECT COUNT(*) FROM figures").fetchone()[0] - before)

    def _rows(self, sql: str, args: tuple[object, ...]) -> list[FigureRow]:
        return [FigureRow(*row) for row in self._db.execute(sql, args)]

    def get(self, book_id: int, page: int) -> FigureRow | None:
        found = self._rows(_ONE_PAGE, (book_id, page))
        return found[0] if found else None

    def pages(self, book_id: int) -> list[int]:
        """PDF pages that have a figure row."""
        return [row.page for row in self._rows(_ALL_PAGES, (book_id,))]

    def pending(self, book_id: int) -> list[FigureRow]:
        """Described pages whose text is saved but not yet embedded (the embedding failed)."""
        return self._rows(_PENDING, (book_id,))

    def pages_to_redo(self, book_id: int, older_than: str | None, no_figure: bool) -> list[int]:
        """Pages described with another prompt version than ``older_than``, and/or no figure."""
        wanted = set()
        for row in self._rows(_ALL_PAGES, (book_id,)):
            if row.status == NO_FIGURE_STATUS and no_figure:
                wanted.add(row.page)
            if older_than and row.status == DESCRIBED and row.prompt_version != older_than:
                wanted.add(row.page)
        return sorted(wanted)

    def save(self, book_id: int, page: int, verdict: Verdict, made_with: Provenance) -> int:
        """Write or replace the page's row; a replaced description's piece link is cleared."""
        caption = verdict.caption or None
        match = _NUMBER.search(caption or "")
        number = match.group(1) if match else None
        fields = (
            verdict.status, verdict.reason, number, caption, verdict.labels or None,
            verdict.visual or None, verdict.context or None, made_with.model,
            made_with.prompt_version, made_with.dpi, _now(), made_with.given_text,
            made_with.text_source,
        )  # fmt: skip
        with self._db:
            self._db.execute(
                "INSERT INTO figures (book_id, page, idx, status, reason, number, caption, labels,"
                " visual, context, model, prompt_version, render_dpi, made_at, given_text, text_source,"
                " piece_id, bbox, crop_path, refers_to) SELECT ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,"
                " ?, ?, ?, NULL, NULL, NULL, NULL ON CONFLICT (book_id, page, idx) DO UPDATE SET"
                " status = excluded.status, reason = excluded.reason, number = excluded.number,"
                " caption = excluded.caption, labels = excluded.labels, visual = excluded.visual,"
                " context = excluded.context, model = excluded.model,"
                " prompt_version = excluded.prompt_version, render_dpi = excluded.render_dpi,"
                " made_at = excluded.made_at, given_text = excluded.given_text,"
                " text_source = excluded.text_source, piece_id = NULL",
                (book_id, page, *fields),
            )
        found = self._db.execute(
            "SELECT id FROM figures WHERE book_id = ? AND page = ? AND idx = 0", (book_id, page)
        )
        return int(found.fetchone()[0])

    def save_dossier(self, book_id: int, page: int, dossier: dossier_module.Dossier) -> int:
        """Write a version 4 record; the old description columns are left as they were."""
        return dossier_module.save(self._db, book_id, page, dossier)

    def view(self, book: str, book_id: int, page: int, data_dir: Path) -> dict[str, object] | None:
        return dossier_module.view(self._db, data_dir, book, book_id, page)

    def fail(self, book_id: int, page: int, reason: str, made_with: Provenance) -> None:
        """Record a page that could not be judged, unless it already holds a description."""
        row = self.get(book_id, page)
        if row is None or row.status == FAILED:
            self.save(book_id, page, Verdict(FAILED, reason=reason), made_with)

    def drop_page(self, book_id: int, page: int) -> int | None:
        """Forget the page's searchable description; return its piece id, for Qdrant."""
        row = self.get(book_id, page)
        with self._db:
            self._db.execute(
                "DELETE FROM figure_pages WHERE book_id = ? AND page = ?", (book_id, page)
            )
            if row is None or row.piece_id is None:
                return None
            self._db.execute(
                "INSERT INTO pieces_fts (pieces_fts, rowid, text) "
                "SELECT 'delete', id, text FROM pieces WHERE id = ?",
                (row.piece_id,),
            )
            self._db.execute("DELETE FROM pieces WHERE id = ?", (row.piece_id,))
            self._db.execute("UPDATE figures SET piece_id = NULL WHERE id = ?", (row.id,))
        return row.piece_id

    def finish(self, record_id: int, vector: list[float] | None) -> int | None:
        """Mark the page as looked at and, for a description, store its piece with its vector."""
        row = self._db.execute(
            "SELECT book_id, page, status, visual, labels, search_text FROM figures WHERE id = ?",
            (record_id,),
        ).fetchone()
        book_id, page, status, visual, labels, stored = row
        with self._db:
            self._db.execute("INSERT OR IGNORE INTO figure_pages VALUES (?, ?)", (book_id, page))
            if status != DESCRIBED or vector is None:
                return None
            text = stored or search_text(visual or "", labels)
            cursor = self._db.execute(
                "INSERT INTO pieces (book_id, position, page, section, text, heading, label, "
                "vector) VALUES (?, ?, ?, ?, ?, '', '', ?)",
                (book_id, FIGURE_BASE - page, page, -page, text, array("f", vector).tobytes()),
            )
            piece_id = int(cursor.lastrowid or 0)
            self._db.execute("INSERT INTO pieces_fts (rowid, text) VALUES (?, ?)", (piece_id, text))
            self._db.execute("UPDATE figures SET piece_id = ? WHERE id = ?", (piece_id, record_id))
        return piece_id
