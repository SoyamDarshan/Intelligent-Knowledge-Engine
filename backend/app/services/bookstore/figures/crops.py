"""Save the picture of a figure page to disk: its crops where that is safe, else the page image.

A wrong crop is worse than none, so a page is cut into pictures only when the PDF itself says
where they are and nothing can be left out:

* the page is not a scan (a scan is one image; its own box is saved as the page image),
* there are at least two raster pictures, each a twentieth of the page or more,
* no other raster image of more than 1.5% of the page (a small one could be a picture too),
* the page has no vector drawing (a chart or diagram drawn in the PDF would be cut away),
* and no two boxes overlap.

Where one stored image holds several drawings, the crop holds them all: coarser, never wrong.
Every other page keeps the whole page (a scan: its own box) and says why in ``note``.
"""

from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.services.bookstore.figures.pages import DRAWN_PATHS, picture_boxes, scan_box

IMAGE_DPI = 130
_CROP_MIN_SHARE = 0.05
_ICON_SHARE = 0.015
_PAD = 4  # PDF points of margin around a crop


@dataclass(frozen=True)
class Saved:
    idx: int  # 0 is the page image, 1 and up are crops in reading order
    path: str  # relative to the data folder
    box: tuple[float, float, float, float]  # PDF points, origin top-left


@dataclass(frozen=True)
class PageImages:
    page: Saved
    crops: tuple[Saved, ...]
    note: str  # "cropped" or "whole page: <why>"


def _reason(page: pymupdf.Page, boxes: list[pymupdf.Rect]) -> str | None:
    """Why this page is not cut into pictures, or None when it can be."""
    area = abs(page.rect) or 1
    big = [box for box in boxes if abs(box) / area >= _CROP_MIN_SHARE]
    if scan_box(page) is not None:
        return "a scanned page is one image"
    if len(big) < 2:
        return "fewer than two pictures in the PDF"
    if any(_ICON_SHARE < abs(box) / area < _CROP_MIN_SHARE for box in boxes):
        return "a smaller image may be a picture too"
    if len(page.get_drawings()) > DRAWN_PATHS:
        return "the page has vector drawings"
    if any(a.intersects(b) for i, a in enumerate(big) for b in big[i + 1 :]):
        return "pictures overlap"
    return None


def _write(page: pymupdf.Page, clip: pymupdf.Rect | None, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    page.get_pixmap(dpi=IMAGE_DPI, clip=clip).save(target)


def _saved(idx: int, rect: pymupdf.Rect, relative: str) -> Saved:
    return Saved(
        idx, relative, (round(rect.x0, 1), round(rect.y0, 1), round(rect.x1, 1), round(rect.y1, 1))
    )


def save_images(pdf: Path, number: int, data_dir: Path, folder: str) -> PageImages:
    """Write the page image (and crops) under ``data_dir/folder``; paths come back relative."""
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(pdf) as document:
        if not 1 <= number <= len(document):
            raise ValueError(f"{pdf.name} has pages 1 to {len(document)}")
        page = document[number - 1]
        scan = scan_box(page)
        whole = f"{folder}/p{number:04d}.png"
        _write(page, scan, data_dir / whole)
        boxes = picture_boxes(page)
        why = _reason(page, boxes)
        base = _saved(0, scan or page.rect, whole)
        if why is not None:
            return PageImages(base, (), f"whole page: {why}")
        big = [b for b in boxes if abs(b) / (abs(page.rect) or 1) >= _CROP_MIN_SHARE]
        crops = []
        for idx, box in enumerate(sorted(big, key=lambda b: (round(b.y0 / 20), b.x0)), start=1):
            clip = (box + (-_PAD, -_PAD, _PAD, _PAD)) & page.rect
            relative = f"{folder}/p{number:04d}_{idx}.png"
            _write(page, clip, data_dir / relative)
            crops.append(_saved(idx, clip, relative))
        return PageImages(base, tuple(crops), "cropped")
