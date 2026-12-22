"""The book list, the text of every piece (stored once, here) and the keyword index."""

import re
import shutil
import sqlite3
from array import array
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from app.services.bookstore.figures.records import FIGURE_BASE, FigureRecords
from app.services.bookstore.pieces import Piece

_SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
    hash TEXT NOT NULL, year INTEGER, pages INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pieces (
    id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL, position INTEGER NOT NULL,
    page INTEGER NOT NULL, section INTEGER NOT NULL, text TEXT NOT NULL,
    heading TEXT NOT NULL, label TEXT NOT NULL, vector BLOB);
CREATE TABLE IF NOT EXISTS figure_pages (
    book_id INTEGER NOT NULL, page INTEGER NOT NULL, PRIMARY KEY (book_id, page));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS pieces_book ON pieces (book_id, position);
CREATE VIRTUAL TABLE IF NOT EXISTS pieces_fts USING fts5(
    text, content='pieces', content_rowid='id', tokenize='porter unicode61');
"""

_WORDS = "a an and are as at be by do does for from how in is it of on or the to vs what why with"
_STOPWORDS = frozenset(_WORDS.split())


@dataclass(frozen=True)
class BookRecord:
    id: int
    path: str
    name: str
    hash: str
    year: int | None
    pages: int
    passages: int


@dataclass(frozen=True)
class StoredPiece:
    id: int
    book_id: int
    position: int
    page: int
    section: int
    text: str

    @property
    def is_figure(self) -> bool:
        return self.position < 0


# A figure description is a piece with a negative position, far below any text piece's
# neighbourhood, and its own section, so it never appears inside a passage (FIGURE_BASE).


# Every query is one literal; values go in as ? parameters, never into the SQL text.
_BOOKS_BY_NAME = (
    "SELECT b.id, b.path, b.name, b.hash, b.year, b.pages,"
    " (SELECT COUNT(*) FROM pieces p WHERE p.book_id = b.id) FROM books b ORDER BY b.name"
)
_BOOK_BY_PATH = (
    "SELECT b.id, b.path, b.name, b.hash, b.year, b.pages,"
    " (SELECT COUNT(*) FROM pieces p WHERE p.book_id = b.id) FROM books b WHERE b.path = ?"
)
_BOOK_BY_HASH = (
    "SELECT b.id, b.path, b.name, b.hash, b.year, b.pages,"
    " (SELECT COUNT(*) FROM pieces p WHERE p.book_id = b.id) FROM books b WHERE b.hash = ?"
)
_PIECES_ON_PAGE = (
    "SELECT id, book_id, position, page, section, text FROM pieces"
    " WHERE book_id = ? AND position >= 0 AND page = ? ORDER BY position"
)
_PIECE_BEFORE_PAGE = (
    "SELECT id, book_id, position, page, section, text FROM pieces"
    " WHERE book_id = ? AND position >= 0 AND page < ? ORDER BY position DESC LIMIT 1"
)
_PIECE_BY_ID = "SELECT id, book_id, position, page, section, text FROM pieces WHERE id = ?"
_SECTION_PIECES = (
    "SELECT id, book_id, position, page, section, text FROM pieces"
    " WHERE book_id = ? AND section = ? ORDER BY position"
)
_SPAN_PIECES = (
    "SELECT id, book_id, position, page, section, text FROM pieces"
    " WHERE book_id = ? AND position BETWEEN ? AND ? ORDER BY position"
)


def match_expression(query: str) -> str:
    """Any of the query's words; quoting keeps FTS5 from reading them as operators."""
    words = re.findall(r"\w+", query.lower())
    chosen = [w for w in words if w not in _STOPWORDS] or words
    return " OR ".join(f'"{w}"' for w in chosen)


class Catalog:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.data_dir = path.parent  # pictures of figures are saved below it
        self._db = sqlite3.connect(path)
        self._db.executescript(_SCHEMA)
        self.figures = FigureRecords(self._db)  # created on open; old stores get it lazily

    def close(self) -> None:
        self._db.close()

    def books(self) -> list[BookRecord]:
        return [BookRecord(*row) for row in self._db.execute(_BOOKS_BY_NAME)]

    def book_by_path(self, path: str) -> BookRecord | None:
        row = self._db.execute(_BOOK_BY_PATH, (path,)).fetchone()
        return BookRecord(*row) if row else None

    def book_by_hash(self, digest: str) -> BookRecord | None:
        row = self._db.execute(_BOOK_BY_HASH, (digest,)).fetchone()
        return BookRecord(*row) if row else None

    def remove(self, path: str) -> None:
        record = self.book_by_path(path)
        if record is None:
            return
        with self._db:
            self._db.execute(
                "INSERT INTO pieces_fts (pieces_fts, rowid, text) "
                "SELECT 'delete', id, text FROM pieces WHERE book_id = ?",
                (record.id,),
            )
            self._db.execute("DELETE FROM pieces WHERE book_id = ?", (record.id,))
            self._db.execute("DELETE FROM figure_pages WHERE book_id = ?", (record.id,))
            self._db.execute(
                "DELETE FROM figure_text WHERE figure_id IN"
                " (SELECT id FROM figures WHERE book_id = ?)",
                (record.id,),
            )
            self._db.execute("DELETE FROM figures WHERE book_id = ?", (record.id,))
            self._db.execute("DELETE FROM books WHERE id = ?", (record.id,))
        shutil.rmtree(self.data_dir / "figures" / str(record.id), ignore_errors=True)

    def compact(self) -> None:
        """Rewrite the keyword index and the file so removed text does not linger on disk."""
        with self._db:
            self._db.execute("INSERT INTO pieces_fts (pieces_fts) VALUES ('optimize')")
        self._db.execute("VACUUM")

    def add(  # noqa: PLR0913 baseline
        self,
        path: str,
        name: str,
        digest: str,
        year: int | None,
        pages: int,
        pieces: Iterable[Piece],
    ) -> tuple[int, list[int]]:
        """Store a book that is not in the catalog; return its id and its piece ids."""
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO books (path, name, hash, year, pages) VALUES (?, ?, ?, ?, ?)",
                (path, name, digest, year, pages),
            )
            book_id = int(cursor.lastrowid or 0)
            ids = []
            for piece in pieces:
                cursor = self._db.execute(
                    "INSERT INTO pieces (book_id, position, page, section, text, heading, label) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        book_id,
                        piece.position,
                        piece.page,
                        piece.section,
                        piece.text,
                        piece.heading,
                        piece.label,
                    ),
                )
                piece_id = int(cursor.lastrowid or 0)
                self._db.execute(
                    "INSERT INTO pieces_fts (rowid, text) VALUES (?, ?)", (piece_id, piece.text)
                )
                ids.append(piece_id)
        return book_id, ids

    def figure_pages_seen(self, book_id: int) -> set[int]:
        rows = self._db.execute("SELECT page FROM figure_pages WHERE book_id = ?", (book_id,))
        return {row[0] for row in rows}

    def add_figure(
        self, book_id: int, page: int, text: str | None, vector: list[float] | None
    ) -> int | None:
        """Mark a page as looked at, storing its description if it has a figure."""
        with self._db:
            self._db.execute("INSERT INTO figure_pages VALUES (?, ?)", (book_id, page))
            if text is None or vector is None:
                return None
            cursor = self._db.execute(
                "INSERT INTO pieces (book_id, position, page, section, text, heading, label, "
                "vector) VALUES (?, ?, ?, ?, ?, '', '', ?)",
                (book_id, FIGURE_BASE - page, page, -page, text, array("f", vector).tobytes()),
            )
            piece_id = int(cursor.lastrowid or 0)
            self._db.execute("INSERT INTO pieces_fts (rowid, text) VALUES (?, ?)", (piece_id, text))
        return piece_id

    def text_on_page(self, book_id: int, page: int) -> list[StoredPiece]:
        """The text pieces starting on a page, else the one running onto it."""
        rows = self._db.execute(_PIECES_ON_PAGE, (book_id, page))
        found = [StoredPiece(*row) for row in rows]
        if found:
            return found
        row = self._db.execute(_PIECE_BEFORE_PAGE, (book_id, page)).fetchone()
        return [StoredPiece(*row)] if row else []

    def save_vectors(self, ids: list[int], vectors: list[list[float]]) -> None:
        with self._db:
            self._db.executemany(
                "UPDATE pieces SET vector = ? WHERE id = ?",
                [(array("f", v).tobytes(), i) for i, v in zip(ids, vectors, strict=True)],
            )

    def saved_vectors(self, book_id: int) -> tuple[list[int], list[list[float]]]:
        rows = self._db.execute(
            "SELECT id, vector FROM pieces WHERE book_id = ? AND vector IS NOT NULL ORDER BY id",
            (book_id,),
        ).fetchall()
        return [row[0] for row in rows], [array("f", row[1]).tolist() for row in rows]

    def claim_model(self, model: str) -> str:
        """Record the model of the first load; return the one the stored vectors came from."""
        with self._db:
            self._db.execute("INSERT OR IGNORE INTO meta VALUES ('model', ?)", (model,))
        return str(self._db.execute("SELECT value FROM meta WHERE key = 'model'").fetchone()[0])

    def piece(self, piece_id: int) -> StoredPiece | None:
        row = self._db.execute(_PIECE_BY_ID, (piece_id,)).fetchone()
        return StoredPiece(*row) if row else None

    def section(self, book_id: int, section: int) -> list[StoredPiece]:
        rows = self._db.execute(_SECTION_PIECES, (book_id, section))
        return [StoredPiece(*row) for row in rows]

    def span(self, book_id: int, first: int, last: int) -> list[StoredPiece]:
        rows = self._db.execute(_SPAN_PIECES, (book_id, first, last))
        return [StoredPiece(*row) for row in rows]

    def keyword_search(self, query: str, limit: int, book_ids: list[int] | None) -> list[int]:
        expression = match_expression(query)
        if not expression:
            return []
        sql = (
            "SELECT p.id FROM pieces_fts JOIN pieces p ON p.id = pieces_fts.rowid "
            "WHERE pieces_fts MATCH ?"
        )
        args: list[str | int] = [expression]
        if book_ids is not None:
            sql += f" AND p.book_id IN ({','.join('?' * len(book_ids))})"
            args += book_ids
        sql += " ORDER BY bm25(pieces_fts) LIMIT ?"
        return [row[0] for row in self._db.execute(sql, [*args, limit])]
