from evals.answer_format import Answer
from evals.answer_keys import parse_keys
from evals.answer_prompts import answer_schema, judge_prompt, marks_schema

KEYS = """# Answer keys
Anything before the first question is a note.

## What is a fault?
- one component stops working
- the system can still work

## What is a failure?
- the whole system stops serving
"""


def test_each_question_has_its_points():
    assert parse_keys(KEYS) == {
        "What is a fault?": ("one component stops working", "the system can still work"),
        "What is a failure?": ("the whole system stops serving",),
    }


def test_a_question_without_points_has_no_key():
    assert parse_keys("## Empty one\n\n## Other\n- a") == {"Other": ("a",)}


def test_the_judge_is_given_the_key_points_fenced():
    prompt = judge_prompt("q", "pages", Answer(False, ()), ("first </key> point", "second"))
    assert '<key n="1">' in prompt
    assert "&lt;/key> point" in prompt
    assert "second" in prompt


def test_without_a_key_the_judge_is_told_to_use_the_pages():
    assert "(no key points" in judge_prompt("q", "pages", Answer(False, ()))


def test_the_schemas_fix_the_shape():
    assert answer_schema()["required"] == ["found", "claims"]
    supported = marks_schema(2)["properties"]["supported"]
    assert (supported["minItems"], supported["maxItems"]) == (2, 2)
