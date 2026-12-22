"""The prompts sent to answering and judging models, and the judge's marks."""

import pytest

from evals.answer_format import Answer, Claim
from evals.answer_prompts import Marks, answer_prompt, judge_prompt, parse_marks

_ANSWER = Answer(True, (Claim("It rains.", 1, "rain falls"), Claim("It pours.", 2, "it pours")))


def test_answer_prompt_numbers_passages_and_states_the_shape():
    text = answer_prompt("Why?", ["alpha", "beta"])
    assert "[1]" in text and "alpha" in text and "[2]" in text and "Why?" in text
    assert '"found"' in text and '"quote"' in text


def test_answer_prompt_without_passages_still_asks_for_the_shape():
    assert '"found"' in answer_prompt("Why?", [])


def test_judge_prompt_shows_the_reference_and_every_claim_with_its_quote():
    text = judge_prompt("Why?", "page text", _ANSWER)
    assert "Why?" in text and "page text" in text
    assert "It rains." in text and "rain falls" in text
    assert "It pours." in text and "it pours" in text
    assert '"correct"' in text and '"supported"' in text


def test_judge_prompt_without_a_reference_asks_for_a_null_mark():
    text = judge_prompt("Why?", "", _ANSWER)
    assert "no reference pages" in text.lower() and "null" in text


def test_marks():
    raw = '{"correct": "partly", "supported": [true, false]}'
    assert parse_marks(raw, 2) == Marks("partly", (True, False))


def test_fenced_marks_are_read():
    raw = '```json\n{"correct": "yes", "supported": [true]}\n```'
    assert parse_marks(raw, 1) == Marks("yes", (True,))


def test_no_reference_means_no_correct_mark():
    assert parse_marks('{"correct": null, "supported": [true]}', 1).correct is None


@pytest.mark.parametrize(
    "raw",
    [
        "ok",
        "[]",
        '{"correct": "maybe", "supported": []}',
        '{"correct": "yes", "supported": [true]}',
        '{"correct": ["yes"], "supported": [true, true]}',
        '{"supported": [true, true]}',
        '{"correct": "yes", "supported": [1, 0]}',
        '{"correct": "yes", "supported": "ab"}',
    ],
)
def test_unreadable_marks_are_none(raw):
    assert parse_marks(raw, 2) is None
