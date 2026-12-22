"""The label: what the model may say, and how the exact NONE rule still holds."""

from app.services.bookstore.figures.label import NOTE, judge_label

GOOD = "PICTURES: 2\nKIND: drawing sequence, photograph\nNUMBER: Figure 4.8\nPRINTED: KEY / FILL"


def test_a_label_has_count_kinds_number_and_printed_words():
    label = judge_label(GOOD)
    assert (label.status, label.count, label.kinds) == (
        "described",
        2,
        "drawing sequence, photograph",
    )
    assert (label.number, label.printed) == ("Figure 4.8", "KEY / FILL")
    assert (
        label.text() == "2 pictures; drawing sequence, photograph; Figure 4.8; printed: KEY / FILL"
    )
    assert "evidence" in NOTE


def test_none_in_a_field_is_empty_and_kinds_outside_the_list_are_dropped():
    label = judge_label("PICTURES: 1\nKIND: diagram of a hand\nNUMBER: none\nPRINTED: none")
    assert (label.kinds, label.number, label.printed) == ("diagram", "", "")


def test_only_the_exact_word_none_means_no_figure():
    assert judge_label("NONE").status == "no_figure"
    assert judge_label("NONE, because it is art").status == "failed"
    assert judge_label("").status == "failed"


def test_a_description_instead_of_a_label_fails_with_a_reason():
    label = judge_label("A cat jumps over a wall.")
    assert label.status == "failed" and "not a label" in label.reason
