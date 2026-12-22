"""Scores per model and question group, and the sheet a person checks the marks on."""

import pytest

from evals.answer_report import review_sheet, summarise, table


def rec(**over):
    base = {
        "model": "m",
        "group": "section",
        "query": "q",
        "retrieved": True,
        "found": True,
        "quotes": [True],
        "supported": [True],
        "correct": "yes",
        "error": None,
        "seconds": 2.0,
        "cost": None,
        "answer": "a",
    }
    return {**base, **over}


def test_partly_is_not_correct_and_failures_count_against():
    records = [
        rec(),
        rec(correct="partly"),
        rec(found=None, correct=None, quotes=[], supported=None),
    ]
    group = summarise(records)["m"]["section"]
    assert group["correct"] == pytest.approx(1 / 3)
    assert group["failed"] == pytest.approx(1 / 3)
    assert group["cost"] is None


def test_unjudged_is_reported_and_not_correct():
    group = summarise([rec(correct=None, supported=None)])["m"]["section"]
    assert group["unjudged"] == 1.0 and group["correct"] == 0.0


def test_a_failed_judge_call_counts_as_failed_not_unjudged():
    group = summarise([rec(error="timeout", correct=None, supported=None)])["m"]["section"]
    assert (group["failed"], group["unjudged"], group["correct"]) == (1.0, 0.0, 0.0)


def test_correct_split_by_retrieval():
    group = summarise([rec(), rec(retrieved=False, correct="no")])["m"]["section"]
    assert (group["correct_when_retrieved"], group["correct_when_missed"]) == (1.0, 0.0)


def test_supported_and_quotes_are_shares_of_claims():
    records = [rec(quotes=[True, True, False], supported=[True, False, False]), rec()]
    group = summarise(records)["m"]["section"]
    assert (group["quotes_found"], group["supported"]) == (0.75, 0.5)


def test_a_claim_with_a_quote_that_was_not_found_is_not_supported():
    group = summarise([rec(quotes=[True, False], supported=[True, True])])["m"]["section"]
    assert (group["quotes_found"], group["supported"]) == (0.5, 0.5)


def test_each_group_reports_how_many_records_it_has():
    group = summarise([rec(), rec(), rec(found=None, correct=None, supported=None)])
    assert group["m"]["section"]["n"] == 3


def test_an_unreadable_judge_reply_shows_in_judged_for_every_group():
    records = [
        rec(group="topic", correct=None),
        rec(group="topic", correct=None, supported=None),
        rec(group="topic", found=False, correct=None, quotes=[], supported=None),
    ]
    assert summarise(records)["m"]["topic"]["judged"] == 0.5


def test_judged_is_nothing_when_nothing_was_answered():
    record = rec(group="unrelated", found=False, correct=None, quotes=[], supported=None)
    assert summarise([record])["m"]["unrelated"]["judged"] is None


def test_topic_has_no_correctness_score():
    record = rec(group="topic", retrieved=None, correct=None)
    group = summarise([record])["m"]["topic"]
    assert group["correct"] is None and group["unjudged"] == 0.0 and group["refused"] is None


def test_unrelated_refusal():
    records = [
        rec(
            group="unrelated",
            found=False,
            correct=None,
            quotes=[],
            supported=None,
            retrieved=None,
        )
    ]
    group = summarise(records)["m"]["unrelated"]
    assert group["refused"] == 1.0 and group["unjudged"] == 0.0
    assert group["correct"] is None and group["quotes_found"] is None


def test_seconds_and_cost_are_means_over_what_was_measured():
    records = [rec(cost=0.5), rec(seconds=4.0, cost=None)]
    group = summarise(records)["m"]["section"]
    assert (group["seconds"], group["cost"]) == (3.0, 0.5)


def test_table_has_a_row_per_model_and_group_and_dashes_for_nothing():
    text = table(summarise([rec(), rec(model="n", group="topic", correct=None)]))
    header, _, first, second = text.splitlines()
    assert "correct_when_missed" in header and "cost" in header
    assert first.startswith("| m | section | 1 | 1.00 |")
    assert second.startswith("| n | topic | 1 | - |")


def test_review_sheet_is_stable_and_limited():
    records = [rec(query=f"q{i}") for i in range(50)]
    assert review_sheet(records) == review_sheet(records)
    assert review_sheet(records).count("## ") == 20
    assert review_sheet(records) == review_sheet(records[::-1])


def test_review_sheet_is_spread_over_models_and_over_the_questions():
    records = [rec(model="a", query=f"q{i:02}") for i in range(40)]
    records += [rec(model="b", query=f"q{i:02}") for i in range(3)]
    sheet = review_sheet(records, count=10)
    assert sheet.count("## ") == 10
    assert sheet.count("— b —") == 3 and sheet.count("— a —") == 7
    assert "q00" in sheet and "q34" in sheet


def test_review_sheet_answer_text_cannot_add_entries():
    sheet = review_sheet([rec(answer="line\n## not an entry")])
    assert [line for line in sheet.splitlines() if line.startswith("## ")] == ["## 1 — m — section"]
    assert "    ## not an entry" in sheet


def test_review_sheet_takes_only_marked_section_and_figure_records():
    records = [
        rec(query="kept-section"),
        rec(query="kept-figure", group="figure", correct="no"),
        rec(query="topic", group="topic", correct=None),
        rec(query="unrelated", group="unrelated", found=False, correct=None),
        rec(query="unjudged", correct=None, supported=None),
    ]
    sheet = review_sheet(records)
    assert sheet.count("## ") == 2
    assert "kept-section" in sheet and "kept-figure" in sheet


def test_review_sheet_shows_the_reference_indented():
    sheet = review_sheet([rec(reference="page one\n## page two")])
    assert "    page one\n    ## page two" in sheet
    assert review_sheet([rec()]).count("## ") == 1


def test_review_sheet_keeps_the_judge_marks_at_the_end():
    records = [
        rec(query="q1", correct="partly", supported=[False]),
        rec(query="q2"),
    ]
    entries, marks = review_sheet(records).split("# Judge's marks")
    assert entries.count("Your mark:") == 2
    assert "partly" not in entries and "correct" not in entries and "supported" not in entries
    assert "1: correct=partly, supported=[False]" in marks
    assert "2: correct=yes, supported=[True]" in marks


def test_review_sheet_indents_the_error():
    sheet = review_sheet([rec(error="bad\n## reply")])
    assert "    bad\n    ## reply" in sheet
    assert [line for line in sheet.splitlines() if line.startswith("## ")] == ["## 1 — m — section"]


def test_table_header_shows_every_metric():
    summary = summarise([rec()])
    header = table(summary).splitlines()[0]
    assert header.strip("| ").split(" | ") == ["model", "group", *summary["m"]["section"]]


def test_trusted_needs_a_yes_with_every_quote_found_and_supported():
    records = [
        rec(),
        rec(correct="partly"),
        rec(quotes=[True, False], supported=[True, True]),
        rec(quotes=[True, True], supported=[True, False]),
        rec(correct="yes", supported=None),
        rec(correct=None, supported=None),
        rec(error="timeout"),
        rec(found=False, correct="no", quotes=[], supported=None),
    ]
    assert summarise(records)["m"]["section"]["trusted"] == 1 / 8


def test_trusted_is_only_scored_where_there_are_reference_pages():
    summary = summarise([rec(group="figure"), rec(group="topic", correct=None)])["m"]
    assert (summary["figure"]["trusted"], summary["topic"]["trusted"]) == (1.0, None)


def test_seconds_leave_out_records_that_failed_to_answer():
    records = [rec(), rec(error="timeout", seconds=0.0)]
    assert summarise(records)["m"]["section"]["seconds"] == 2.0


def test_the_judges_cost_has_its_own_column():
    records = [rec(cost=0.5, judge_cost=0.25), rec(judge_cost=None), rec()]
    group = summarise(records)["m"]["section"]
    assert (group["cost"], group["judge_cost"]) == (0.5, 0.25)


def test_review_sheet_leaves_out_refusals():
    refusal = rec(query="refused", found=False, correct="no", quotes=[], supported=None)
    assert "refused" not in review_sheet([rec(), refusal])
