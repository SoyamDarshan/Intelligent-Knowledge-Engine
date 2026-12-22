"""Pointing text: the book's own words about a figure page, exact, with kind and page."""

from app.services.bookstore.figures.text.pointing import (
    CAPTION,
    NAMES,
    NEARBY,
    NO_POINTING_TEXT,
    NOISY_TEXT,
    collect_pointing,
)

WORDS = "The animator draws the cat as it jumps over the wall and lands on its paws today. "


def kinds(found):
    return [(p.page, p.kind) for p in found.pieces]


def test_caption_naming_sentences_and_nearby_text_are_kept_apart_and_exact():
    pages = [
        WORDS * 3 + "The page before ends here.",
        "Figure 6.10 The cat at the top of the jump.  " + WORDS * 2,
        "As Fig. 6.10 shows, the legs fold early. " + WORDS,
        WORDS,
        "Fig. 6.10 is named two pages on. " + WORDS,
        "Too far away to count. Figure 6.10 here.",
    ]
    found = collect_pointing(pages, [], 2)

    assert [p.text for p in found.of_kind(CAPTION)] == [
        "Figure 6.10 The cat at the top of the jump."
    ]
    # page 5 is three pages away: out of reach
    assert [(p.page, p.text) for p in found.of_kind(NAMES)] == [
        (3, "As Fig. 6.10 shows, the legs fold early.")
    ]
    own = [p for p in found.of_kind(NEARBY) if p.page == 2][0]
    assert own.text == " ".join(pages[1].split())  # only white space is collapsed
    assert found.flags == ()


def test_the_page_before_and_after_give_their_nearest_words_only():
    pages = [
        "start " + "word " * 400 + "last words before.",
        "Page two words.",
        "first words after " + "word " * 400,
    ]
    found = collect_pointing(pages, [], 2)
    before = [p for p in found.of_kind(NEARBY) if p.page == 1][0].text
    after = [p for p in found.of_kind(NEARBY) if p.page == 3][0].text
    assert before.endswith("last words before.") and len(before) <= 600
    assert after.startswith("first words after") and len(after) <= 600


def test_a_page_with_no_caption_and_no_naming_sentence_is_flagged():
    found = collect_pointing([WORDS * 3, WORDS * 3, WORDS * 3], [], 2)
    assert NO_POINTING_TEXT in found.flags and NOISY_TEXT not in found.flags
    assert {kind for _, kind in kinds(found)} == {NEARBY}


def test_a_phrase_pointing_at_the_printed_page_counts_as_naming_the_figure():
    pages = [WORDS, "Look at the sketch on page 41 for timing. " + WORDS, WORDS]
    found = collect_pointing(pages, ["", "", "41"], 3)
    assert [(p.page, p.kind) for p in found.pieces if p.kind == NAMES] == [(2, NAMES)]


def test_text_that_is_mostly_not_words_is_flagged_noisy_and_kept():
    noise = "l1| ~~ x7; #@ ,, 'v ww .. 0o 1l | || ;; " * 10
    found = collect_pointing([noise], [], 1)
    assert NOISY_TEXT in found.flags
    assert found.pieces[0].text == " ".join(noise.split())


def test_the_first_and_last_page_have_no_neighbour_beyond_the_book():
    assert [p.page for p in collect_pointing([WORDS], [], 1).pieces] == [1]


def test_the_caption_of_a_neighbouring_figure_is_not_said_to_name_this_one():
    pages = [
        "Figure 4.7 The image on the left is lit by the key light only. " + WORDS,
        "Figure 4.8 The image on the left is lit by the fill light only. " + WORDS,
        "Figure 4.9 The image on the left is lit by the bounce light only. " + WORDS,
    ]
    found = collect_pointing(pages, [], 2)
    assert found.of_kind(NAMES) == []
    assert [p.text for p in found.of_kind(CAPTION)][0].startswith("Figure 4.8")
