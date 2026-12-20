"""Crops only where the PDF itself says where the pictures are; otherwise the whole page."""

import pymupdf
import pytest

from app.services.bookstore.figures.crops import save_images


def make(tmp_path, images, draw=0):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), "Some words about the pictures.")
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
    picture.clear_with(120)
    for rect in images:
        page.insert_image(pymupdf.Rect(*rect), pixmap=picture)
    for n in range(draw):
        page.draw_line((50, 700 + n % 40), (500, 701 + n % 40))
    path = tmp_path / "b.pdf"
    doc.save(path)
    return path


def test_two_separate_pictures_are_cropped_in_reading_order(tmp_path):
    pdf = make(tmp_path, [(50, 400, 250, 600), (50, 100, 250, 300)])
    saved = save_images(pdf, 1, tmp_path / "data", "figures/1")

    assert saved.note == "cropped" and saved.page.path == "figures/1/p0001.png"
    assert [c.path for c in saved.crops] == ["figures/1/p0001_1.png", "figures/1/p0001_2.png"]
    assert saved.crops[0].box[1] < saved.crops[1].box[1]  # the upper picture first
    for item in (saved.page, *saved.crops):
        assert (tmp_path / "data" / item.path).read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize(
    ("images", "draw", "why"),
    [
        ([(50, 100, 450, 500)], 0, "fewer than two"),
        ([(50, 100, 250, 300), (200, 250, 400, 450)], 0, "overlap"),
        ([(50, 100, 250, 300), (300, 100, 500, 300)], 30, "vector"),
        ([(50, 100, 250, 300), (300, 100, 500, 300), (450, 20, 550, 120)], 0, "smaller image"),
    ],
)
def test_the_whole_page_is_kept_when_a_crop_could_be_wrong(tmp_path, images, draw, why):
    saved = save_images(make(tmp_path, images, draw), 1, tmp_path / "data", "figures/1")
    assert saved.crops == () and saved.note.startswith("whole page") and why in saved.note
    assert (tmp_path / "data" / saved.page.path).is_file()


def test_a_page_outside_the_book_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="pages 1 to 1"):
        save_images(make(tmp_path, []), 5, tmp_path / "data", "figures/1")
