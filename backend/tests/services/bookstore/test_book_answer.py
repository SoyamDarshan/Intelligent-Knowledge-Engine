import pytest

from app.services.bookstore.figures.answer import DESCRIBED, FAILED, NO_FIGURE_STATUS, judge

TWO = """1. KIND: photograph
   SEEN: a cat on a bicycle
   PRINTED: "TOUR 3"
   CAPTION: Figure 2.4 The cat rides.
   NEARBY: none
2. KIND: diagram
   SEEN: three circles joined by lines
   PRINTED: none
   CAPTION: none
   NEARBY: the text says the circles are lights"""


def test_exactly_none_is_no_figure():
    assert judge("NONE").status == NO_FIGURE_STATUS
    assert judge("  NONE\n").status == NO_FIGURE_STATUS


@pytest.mark.parametrize(
    "answer",
    [
        "NONE of the labels are readable, but a diagram shows two boxes.",
        "None of the labels are legible.",
        "NONE.",
        "This is an artistic illustration, not a technical figure. Therefore: NONE",
    ],
)
def test_an_answer_that_only_mentions_none_fails_with_a_reason(answer):
    verdict = judge(answer)

    assert verdict.status == FAILED and "NONE" in verdict.reason and not verdict.text


def test_a_plain_description_with_the_word_in_lower_case_is_kept():
    verdict = judge("Two boxes. Labels: none. A caption reads 'none of us'.")

    assert verdict.status == DESCRIBED and verdict.text.startswith("Two boxes")


def test_an_empty_answer_fails():
    assert judge("  ").status == FAILED


def test_numbered_items_fill_separate_fields():
    verdict = judge(TWO)

    assert verdict.status == DESCRIBED
    assert (
        verdict.visual
        == "1. photograph: a cat on a bicycle\n2. diagram: three circles joined by lines"
    )
    assert verdict.labels == '1. "TOUR 3"'
    assert verdict.caption == "1. Figure 2.4 The cat rides."
    assert verdict.context == "2. the text says the circles are lights"
    assert "circles" not in verdict.labels + verdict.caption
    assert "lights" not in verdict.text  # nearby text is never merged into the searched text
    assert verdict.text.endswith('Printed on the picture: 1. "TOUR 3"')


def test_none_inside_the_fields_is_not_a_verdict():
    answer = (
        "1. KIND: drawing\n   SEEN: a hand\n   PRINTED: NONE\n   CAPTION: none\n   NEARBY: none"
    )

    verdict = judge(answer)

    assert (
        verdict.status == DESCRIBED and verdict.labels == "" and verdict.visual == "drawing: a hand"
    )


def test_a_revised_answer_replaces_the_first_one():
    answer = (
        "1. KIND: drawing\n   SEEN: first try\n2. KIND: drawing\n   SEEN: second part\n"
        "Revised output:\n1. KIND: drawing\n   SEEN: the whole set\n   PRINTED: none"
    )

    assert judge(answer).visual == "drawing: the whole set"


def test_a_picture_listed_twice_is_kept_once():
    twice = "1. KIND: diagram\n   SEEN: six panels\n2. KIND: diagram\n   SEEN: Six panels\n"
    same = twice.replace("Six panels", "same as above, six panels")

    assert judge(twice).visual == "diagram: six panels"
    assert judge(same).visual == "diagram: six panels"


V3 = (
    "1. KIND: drawing\n   SEEN: a man on his toes, the shoes are unclear\n"
    "   BOOK SAYS: the text says the pose is a tiptoe stance\n   PRINTED: none\n"
    "   CAPTION: Figure 4.1 A stance."
)


def test_what_the_book_says_is_marked_and_kept_apart_from_what_is_seen():
    verdict = judge(V3)
    assert verdict.status == DESCRIBED
    assert verdict.visual == (
        "drawing: a man on his toes, the shoes are unclear "
        "[The book text says: the text says the pose is a tiptoe stance]"
    )
    assert verdict.context == "the text says the pose is a tiptoe stance"
    assert verdict.caption == "Figure 4.1 A stance."
