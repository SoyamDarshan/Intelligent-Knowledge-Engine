import json
from pathlib import Path

from evals.score import evaluate, rank, worse

PAGED = {"group": "section", "query": "q", "books": ["clean"], "pages": [10, 12]}


def hit(book, page, page_end=None):
    return {"book": book, "page": page, "page_end": page_end or page}


def test_rank_needs_the_book_and_an_overlapping_page():
    results = [hit("Other", 11), hit("Clean Code", 30), hit("Clean Code", 8, 10)]

    assert rank(PAGED, results) == 3
    assert rank(PAGED, results[:2]) == 0


def test_unrelated_questions_pass_only_when_nothing_comes_back():
    questions = [PAGED, {"group": "unrelated", "query": "u", "books": []}]

    run = evaluate(questions, lambda q: [hit("Clean Code", 11)])

    assert run["outcomes"] == {"q": 1, "u": 0}
    assert run["metrics"]["section hit@1"] == 1.0
    assert run["metrics"]["unrelated returned nothing"] == 0.0


def test_worse_lists_lower_ranks_and_new_misses_only():
    before = {"a": 1, "b": 3, "c": 0, "d": 2}

    assert worse(before, {"a": 2, "b": 1, "c": 4, "d": 0}) == ["a", "d"]


def test_the_question_file_is_well_formed():
    path = Path(__file__).parents[1] / "evals" / "questions.json"
    questions = json.loads(path.read_text(encoding="utf-8"))

    assert len({q["query"] for q in questions}) == len(questions)
    assert all(bool(q["books"]) == (q["group"] != "unrelated") for q in questions)
