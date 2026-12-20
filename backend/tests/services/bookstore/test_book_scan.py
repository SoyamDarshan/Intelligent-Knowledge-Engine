import pymupdf
import pytest

from app.services.bookstore.figures.pages import figure_pages, figure_png, page_png, scan_box


def _picture():
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), False)
    pixmap.clear_with(90)
    return pixmap


def make(path, pages):
    """pages: list of (image rect, copies, text rect or None, text)."""
    doc = pymupdf.open()
    for image, copies, text_rect, text in pages:
        page = doc.new_page(width=600, height=800)
        for _ in range(copies):
            page.insert_image(pymupdf.Rect(*image), pixmap=_picture())
        if text_rect:
            page.insert_textbox(pymupdf.Rect(*text_rect), text, fontsize=10)
    doc.save(path)


FULL = (0, 0, 600, 800)
PADDED = (150, 200, 450, 600)
WORDS = "scanned words in a layer " * 6


def test_a_full_page_scan_is_chosen_without_the_white_margin(tmp_path):
    make(tmp_path / "a.pdf", [(FULL, 1, (100, 100, 500, 300), WORDS)])

    assert figure_pages(tmp_path / "a.pdf") == [1]  # one picture of 100%: the old rule said no


def test_a_picture_stored_twice_counts_once(tmp_path):
    big = (0, 0, 600, 560)  # about half the page; twice it passes the old 85% limit
    make(tmp_path / "a.pdf", [(big, 2, (100, 100, 500, 300), WORDS)])

    with pymupdf.open(tmp_path / "a.pdf") as doc:
        box = scan_box(doc[0])
    assert box is not None and abs(box) < 0.6 * 600 * 800  # twice it would be 98%
    assert figure_pages(tmp_path / "a.pdf") == [1]


def test_a_padded_scan_is_rendered_by_its_own_box(tmp_path):
    make(tmp_path / "a.pdf", [(PADDED, 1, (180, 230, 420, 400), WORDS)])

    whole = pymupdf.Pixmap(page_png(tmp_path / "a.pdf", 1, 72))
    cropped = pymupdf.Pixmap(figure_png(tmp_path / "a.pdf", 1, 72))

    assert (whole.width, whole.height) == (600, 800)
    assert (cropped.width, cropped.height) == (300, 400)


def test_a_born_digital_page_is_not_a_scan_and_renders_whole(tmp_path):
    # a picture in the top half, body text underneath: text lies outside the picture
    make(tmp_path / "a.pdf", [((100, 50, 500, 350), 1, (50, 400, 550, 700), WORDS * 4)])

    with pymupdf.open(tmp_path / "a.pdf") as doc:
        assert scan_box(doc[0]) is None
    assert figure_png(tmp_path / "a.pdf", 1) == page_png(tmp_path / "a.pdf", 1)
    assert figure_pages(tmp_path / "a.pdf") == [1]  # chosen by the old share rule, as before


def test_a_picture_only_page_keeps_the_old_rule(tmp_path):
    make(tmp_path / "a.pdf", [(FULL, 1, None, "")])

    with pymupdf.open(tmp_path / "a.pdf") as doc:
        assert scan_box(doc[0]) is None
    assert figure_pages(tmp_path / "a.pdf") == []


def test_page_numbers_are_checked(tmp_path):
    make(tmp_path / "a.pdf", [(FULL, 1, None, "")])

    with pytest.raises(ValueError, match="pages 1 to 1"):
        figure_png(tmp_path / "a.pdf", 5)
