"""Which pages of a PDF hold a figure, and what a page looks like."""

import re
from pathlib import Path

import pymupdf

_CAPTION = re.compile(r"^\s*(Figure|FIGURE|Fig\.)\s*[\dIA-Z]+[.\-–]?\d*", re.M)
# Share of the page covered by pictures: smaller is an icon, larger is usually a scanned page.
_PICTURE_SHARE = (0.08, 0.85)
_DRAWN_PATHS = 20
SEARCH_DPI = 110


def _has_figure(page: pymupdf.Page) -> bool:
    boxes = (pymupdf.Rect(i["bbox"]) & page.rect for i in page.get_image_info())
    share = sum(abs(box) for box in boxes) / (abs(page.rect) or 1)
    if _PICTURE_SHARE[0] < share < _PICTURE_SHARE[1]:
        return True
    return bool(_CAPTION.search(str(page.get_text()))) and len(page.get_drawings()) > _DRAWN_PATHS


def figure_pages(path: Path) -> list[int]:
    """Page numbers, counted from 1."""
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as document:
        return [
            number for number, page in enumerate(document.pages(), start=1) if _has_figure(page)
        ]


def page_png(path: Path, number: int, dpi: int = SEARCH_DPI) -> bytes:
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as document:
        if not 1 <= number <= len(document):
            raise ValueError(f"{path.name} has pages 1 to {len(document)}")
        png: bytes = document[number - 1].get_pixmap(dpi=dpi).tobytes("png")
        return png
