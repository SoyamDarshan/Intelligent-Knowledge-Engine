"""What the web page shows of the store: the book names and pictures of their pages."""

from pathlib import Path

import pymupdf

from app.services.bookstore.catalog import Catalog

_DPI = 110


def book_names(data_dir: Path) -> list[str]:
    catalog = Catalog(data_dir / "books.db")
    try:
        return [book.name for book in catalog.books()]
    finally:
        catalog.close()


def page_image(data_dir: Path, book: str, page: int) -> bytes | None:
    """A PNG of one PDF page (from 1) of a loaded book; None when there is none to show.

    The file comes from the catalog, never from the caller.
    """
    catalog = Catalog(data_dir / "books.db")
    try:
        record = next((found for found in catalog.books() if found.name == book), None)
    finally:
        catalog.close()
    if record is None:
        return None
    path = Path(record.path)
    if path.suffix.lower() != ".pdf" or not path.is_file():
        return None
    with pymupdf.open(path) as document:
        if not 1 <= page <= document.page_count:
            return None
        return bytes(document[page - 1].get_pixmap(dpi=_DPI).tobytes("png"))
