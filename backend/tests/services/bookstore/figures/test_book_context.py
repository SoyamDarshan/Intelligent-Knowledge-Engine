"""Which of the book's own text goes to the vision model with a figure page."""

from app.services.bookstore.figures.text import context
from app.services.bookstore.figures.text.context import collect

FILLER = "The animator draws the cat as it jumps over the wall and lands on its paws today. "


def book(**pages):
    """Pages 1..n from page1=..., page2=...; a missing page is plain filler."""
    count = max(int(name[4:]) for name in pages)
    return [pages.get(f"page{n}", FILLER * 3) for n in range(1, count + 1)]


def test_a_figure_number_on_the_page_pulls_in_the_sentences_that_name_it():
    pages = book(
        page3=FILLER + "Figure 6.10 The cat at the top of the jump. " + FILLER,
        page4="As Fig. 6.10 shows, the legs fold early. Another thing is said here. " + FILLER,
        page9="Figure 6.10 is named far away, and so is every other thing. " + FILLER,
    )
    found = collect(pages, [], 3)
    assert found.case == "figure-numbers"
    assert found.pages == (3, 4)
    assert "As Fig. 6.10 shows, the legs fold early." in found.text
    assert "Another thing is said here." not in found.text
    assert "far away" not in found.text


def test_a_pointer_phrase_with_the_printed_page_number_is_found():
    pages = book(
        page2="Study the sketch on page 41 for the timing. " + FILLER,
        page3="Some words that name no figure at all but are real words. " + FILLER,
        page4="The drawing below shows the pose again. " + FILLER,
    )
    found = collect(pages, ["", "", "41", ""], 3)
    assert found.case == "pointer-phrases"
    assert "sketch on page 41" in found.text and "drawing below" in found.text


def test_a_direction_phrase_two_pages_away_is_not_a_pointer():
    pages = book(page1="The drawing below shows it. " + FILLER, page3="Plain words only here. " * 6)
    assert collect(pages, [], 3).case == "nearby-text"


def test_without_numbers_or_pointers_the_nearest_text_is_used():
    pages = book(page2="Before the picture " + FILLER * 8, page3=FILLER * 3, page4=FILLER * 8)
    found = collect(pages, [], 3)
    assert found.case == "nearby-text"
    assert found.pages == (2, 3, 4)
    assert "Text just before this page" in found.text and "Text just after" in found.text


def test_the_text_is_capped_and_says_so():
    found = collect(book(page1=("Figure 2 " + FILLER) * 60), [], 1)
    assert found.capped
    assert len(found.text) < context.OWN_CAP + 200
    assert found.source().count('"capped": true') == 1


def test_a_page_with_no_usable_words_has_no_text():
    noise = "l1| ~~ x7; #@ ,, 'v ww .. 0o 1l | || ;; "
    found = collect(book(page1=noise * 20), [], 1)
    assert (found.case, found.text, found.pages, found.usable) == ("none", "", (), False)


def test_the_source_names_the_case_and_the_pages():
    found = collect(book(page2="Fig. 4 " + FILLER * 2, page3="Fig. 4 is the one. " + FILLER), [], 2)
    source = found.source()
    assert '"case": "figure-numbers"' in source and '"pages": [2, 3]' in source
