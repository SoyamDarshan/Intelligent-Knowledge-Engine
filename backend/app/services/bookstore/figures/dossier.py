"""What a figure record keeps (version 4) and how it is written to and read from ``books.db``.

Beside the old description columns (which stay as they were, never deleted) a page's row gets:
the pointing text as separate pieces in ``figure_text`` (exact words, kind and page), the saved
picture (the page image, and crops in extra rows), the printed page number, the model's label
and the flags. ``search_text`` is what is embedded: the pointing text plus the label.
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.services.bookstore.figures.crops import PageImages
from app.services.bookstore.figures.label import NOTE, Label
from app.services.bookstore.figures.text.pointing import CAPTION, NAMES, NEARBY, Pointing

CROP = "crop"  # status of the extra rows that hold one crop each
_SEARCH_NEARBY_CHARS = 800
_UPSERT = (
    "INSERT INTO figures (book_id, page, idx, status, reason, number, caption, label, flags,"
    " printed_page, crop_path, bbox, crop_note, search_text, model, prompt_version, render_dpi,"
    " made_at, piece_id) VALUES (?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)"
    " ON CONFLICT (book_id, page, idx) DO UPDATE SET status = excluded.status,"
    " reason = excluded.reason, number = excluded.number, caption = excluded.caption,"
    " label = excluded.label, flags = excluded.flags, printed_page = excluded.printed_page,"
    " crop_path = excluded.crop_path, bbox = excluded.bbox, crop_note = excluded.crop_note,"
    " search_text = excluded.search_text, model = excluded.model,"
    " prompt_version = excluded.prompt_version, render_dpi = excluded.render_dpi,"
    " made_at = excluded.made_at, piece_id = NULL"
)
_CROP_ROW = (
    "INSERT INTO figures (book_id, page, idx, status, crop_path, bbox, model, prompt_version,"
    " render_dpi, made_at) VALUES (?, ?, ?, 'crop', ?, ?, ?, ?, ?, ?)"
)
_TEXTS = "SELECT page, kind, text FROM figure_text WHERE figure_id = ? ORDER BY ord"
_CROPS = "SELECT idx, crop_path, bbox FROM figures WHERE book_id = ? AND page = ? AND idx > 0"
_ROW = (
    "SELECT id, status, reason, label, flags, printed_page, crop_path, bbox, crop_note, model,"
    " prompt_version, render_dpi, search_text, visual FROM figures"
    " WHERE book_id = ? AND page = ? AND idx = 0"
)


@dataclass(frozen=True)
class Dossier:
    pointing: Pointing
    images: PageImages | None  # None when the page holds no figure
    printed_page: str
    label: Label
    made_with: tuple[str, str, int]  # model, prompt version, dpi

    def search_text(self) -> str:
        """Pointing text and the label: nothing a model wrote about what a picture shows."""
        lines = [
            f"{p.kind} (page {p.page}): {p.text}" for p in self.pointing.pieces if p.kind != NEARBY
        ]
        if (
            not lines
        ):  # no caption and nothing names the figure: the page's own words are all there is
            own = [
                p.text
                for p in self.pointing.of_kind(NEARBY)
                if p.page == self.pointing.pieces[-1].page
            ]
            lines = [f"nearby text: {' '.join(own)[:_SEARCH_NEARBY_CHARS]}"] if own else []
        label = self.label.text()
        return "\n".join([*lines, f"{NOTE}: {label}"] if label else lines)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _caption(pointing: Pointing) -> str | None:
    captions = pointing.of_kind(CAPTION)
    return " ".join(p.text for p in captions) or None


def save(db: sqlite3.Connection, book_id: int, page: int, dossier: Dossier) -> int:
    """Write the page's row, its text pieces and its crops; old description columns stay."""
    model, version, dpi = dossier.made_with
    label, images = dossier.label, dossier.images
    row = (
        book_id, page, label.status, label.reason, label.number or None, _caption(dossier.pointing),
        json.dumps({"pictures": label.count, "kind": label.kinds, "number": label.number,
                    "printed": label.printed}),
        ",".join(dossier.pointing.flags), dossier.printed_page or None,
        images.page.path if images else None, json.dumps(images.page.box) if images else None,
        images.note if images else None, dossier.search_text(), model, version, dpi, _now(),
    )  # fmt: skip
    with db:
        db.execute(_UPSERT, (*row,))
        record_id = int(db.execute(
            "SELECT id FROM figures WHERE book_id = ? AND page = ? AND idx = 0", (book_id, page)
        ).fetchone()[0])  # fmt: skip
        db.execute("DELETE FROM figure_text WHERE figure_id = ?", (record_id,))
        db.execute(
            "DELETE FROM figures WHERE book_id = ? AND page = ? AND idx > 0", (book_id, page)
        )
        for order, piece in enumerate(dossier.pointing.pieces):
            db.execute(
                "INSERT INTO figure_text (figure_id, ord, page, kind, text) VALUES (?, ?, ?, ?, ?)",
                (record_id, order, piece.page, piece.kind, piece.text),
            )
        for crop in images.crops if images else ():
            db.execute(
                _CROP_ROW,
                (
                    book_id,
                    page,
                    crop.idx,
                    crop.path,
                    json.dumps(crop.box),
                    model,
                    version,
                    dpi,
                    _now(),
                ),
            )
    return record_id


def view(
    db: sqlite3.Connection, data_dir: Path, book: str, book_id: int, page: int
) -> dict[str, object] | None:
    """The record as a reader gets it, or None when the page has no row."""
    row = db.execute(_ROW, (book_id, page)).fetchone()
    if row is None:
        return None
    (rid, status, reason, label, flags, printed, image, box, note, model, version, dpi, _, old) = (
        row
    )
    out: dict[str, object] = {
        "book": book,
        "pdf_page": page,
        "printed_page": printed,
        "status": status,
    }
    if reason:
        out["reason"] = reason
    if label is None:  # a row made before version 4: only the old model-written description
        out["old_description"] = old
        out["note"] = "made before figure records: a model's description, not evidence"
        return out
    texts = [{"page": p, "kind": k, "text": t} for p, k, t in db.execute(_TEXTS, (rid,))]
    crops = [
        {"image": str(data_dir / c), "box": json.loads(b)}
        for _, c, b in db.execute(_CROPS, (book_id, page))
    ]
    out |= {
        "pointing_text": texts, "flags": [f for f in (flags or "").split(",") if f],
        "image": str(data_dir / image) if image else None, "box": json.loads(box) if box else None,
        "crops": crops, "crop_note": note,
        "label": {**json.loads(label), "note": NOTE},
        "made_with": {"model": model, "prompt_version": version, "dpi": dpi},
    }  # fmt: skip
    if old:
        out["old_description"] = old
    return out


__all__ = ["CAPTION", "CROP", "NAMES", "Dossier", "save", "view"]
