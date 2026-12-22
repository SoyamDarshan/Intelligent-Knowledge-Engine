import time

import pytest

from evals.answer_format import Answer, Claim, parse_answer, quote_found

REPLY = (
    '{"found": true, "claims": [{"text": "t", "source": 1, "quote": "a fault is not a failure"}]}'
)


def test_parses_plain_and_fenced_json():
    assert parse_answer(REPLY) == parse_answer(f"```json\n{REPLY}\n```")
    answer = parse_answer(REPLY)
    assert answer is not None
    assert answer.claims[0].source == 1


def test_not_found_needs_no_claims():
    assert parse_answer('{"found": false, "claims": []}') == Answer(False, ())


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "The answer is 4.",
        "[1]",
        '{"found": "yes"}',
        '{"found": true, "claims": [{"text": "t", "source": "one", "quote": "q"}]}',
        '{"found": true, "claims": []}',
        '{"found": true, "claims": [{"text": "t", "source": true, "quote": "q"}]}',
        '{"found": true, "claims": [{"text": "t", "source": 1}]}',
        '{"found": true, "claims": ["q"]}',
        '{"found": false, "claims": "none"}',
        "[" * 100_000,
    ],
)
def test_wrong_shape_is_none(raw):
    assert parse_answer(raw) is None


@pytest.mark.parametrize(
    "passage",
    [
        "A fault is not\na failure.",
        "a fault is not a fail-\nure",
        "a fault is not a fail\u00ad\nure",
    ],
)
def test_quote_survives_extraction_noise(passage):
    assert quote_found(Claim("t", 1, "a fault is not a failure"), [passage])


def test_compound_word_broken_at_its_hyphen_is_found():
    assert quote_found(Claim("t", 1, "a well-known fault"), ["a well-\nknown fault"])


def test_quote_survives_ligatures_and_curly_quotes():
    assert quote_found(Claim("t", 1, 'the "first" file'), ["the \u201cfirst\u201d \ufb01le"])


@pytest.mark.parametrize("source, quote", [(0, "abc"), (2, "abc"), (1, "xyz"), (1, "  ")])
def test_bad_source_or_quote_is_not_found(source, quote):
    assert not quote_found(Claim("t", source, quote), ["abc"])


@pytest.mark.parametrize(
    "quote, passage",
    [
        ("consistent reads", "inconsistent reads"),
        ("safe", "unsafe"),
        ("latency is 5", "latency is 50 ms"),
        ("latency is 5", "latency is 5.5 ms"),
        ("5 ms", "latency is 0.5 ms"),
    ],
)
def test_quote_cut_from_a_longer_word_or_number_is_not_found(quote, passage):
    assert not quote_found(Claim("t", 1, quote), [passage])


@pytest.mark.parametrize(
    "quote, passage",
    [
        ("safe", "unsafe, but this is safe."),
        ("latency is 5", "latency is 5. Then"),
        ("(safe)", "un(safe)ty"),
    ],
)
def test_quote_on_word_edges_is_found(quote, passage):
    assert quote_found(Claim("t", 1, quote), [passage])


def test_not_found_drops_any_claims():
    raw = '{"found": false, "claims": [{"text": "t", "source": 1, "quote": "q"}, "junk"]}'
    assert parse_answer(raw) == Answer(False, ())


def test_unclosed_fence_with_many_newlines_is_rejected_quickly():
    start = time.perf_counter()
    assert parse_answer("```json" + "\n" * 3000 + "x") is None
    assert time.perf_counter() - start < 1


@pytest.mark.parametrize(
    "quote, passage",
    [
        ("of a service.", "of a service [28]."),
        ("faults and failures: a fault", "faults and failures [37, 38, 39]:\na fault"),
        ("correctly\u2014for example", "correctly\u2014\nfor example"),
        ("mean 'working correctly,' then", "mean \u201cworking correctly,\u201d then"),
    ],
)
def test_quote_survives_reference_marks_dashes_and_quote_style(quote, passage):
    assert quote_found(Claim("t", 1, quote), [passage])


def test_index_in_brackets_is_not_taken_for_a_reference_mark():
    assert not quote_found(Claim("t", 1, "reads a[1] first"), ["reads a[0] first"])
