"""Which pages of a PDF hold a figure, and what a page looks like."""

import re
from pathlib import Path

import pymupdf

_CAPTION = re.compile(r"^\s*(Figure|FIGURE|Fig\.)\s*[\dIA-Z]+[.\-–]?\d*", re.M)
# Share of the page covered by pictures: smaller is an icon, larger is usually a scanned page.
_PICTURE_SHARE = (0.08, 0.85)
_DRAWN_PATHS = 20
_SCAN_MIN_SHARE = 0.2
_TEXT_INSIDE = 0.8  # share of the text layer's area that lies on the picture
SEARCH_DPI = 110


def _unique_boxes(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Image boxes inside the page; a box stored twice at the same place counts once."""
    seen: set[tuple[int, ...]] = set()
    boxes = []
    for info in page.get_image_info():
        box = pymupdf.Rect(info["bbox"]) & page.rect
        key = tuple(round(value) for value in box)
        if not box.is_empty and key not in seen:
            seen.add(key)
            boxes.append(box)
    return boxes


def scan_box(page: pymupdf.Page) -> pymupdf.Rect | None:
    """Where a scanned page's picture lies, or None for a page that is not a scan.

    A scan is a page whose images tile one area of at least a fifth of the page (the page may
    be padded with white) and whose text layer, if it has one, lies inside that area. Pages
    with no text are never taken for scans, so a born-digital picture page keeps its old
    treatment.
    """
    boxes = _unique_boxes(page)
    words = page.get_text("words")
    if not boxes or not words:
        return None
    area = pymupdf.Rect(boxes[0])
    for box in boxes[1:]:
        area |= box
    if abs(area) < _SCAN_MIN_SHARE * abs(page.rect) or sum(map(abs, boxes)) < 0.9 * abs(area):
        return None
    text = pymupdf.Rect(words[0][:4])
    for word in words[1:]:
        text |= pymupdf.Rect(word[:4])
    return area if abs(text) > 0 and abs(text & area) >= _TEXT_INSIDE * abs(text) else None


def _has_figure(page: pymupdf.Page) -> bool:
    if scan_box(page) is not None:
        return True  # a scanned page is always looked at, padded or not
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


def figure_png(path: Path, number: int, dpi: int = SEARCH_DPI) -> bytes:
    """What the vision model sees: the page, or only the picture's own box for a scan."""
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as document:
        if not 1 <= number <= len(document):
            raise ValueError(f"{path.name} has pages 1 to {len(document)}")
        page = document[number - 1]
        png: bytes = page.get_pixmap(dpi=dpi, clip=scan_box(page)).tobytes("png")
        return png
