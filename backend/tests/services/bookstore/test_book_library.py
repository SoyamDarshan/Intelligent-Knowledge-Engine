"""The book store as the web app uses it: search for chat, and uploads loaded as jobs."""

import pytest

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.library import Library, context_prompt, safe_name, sources
from app.services.bookstore.search import Passage
from book_fakes import FakeIndex


@pytest.fixture
def library(tmp_path):
    index = FakeIndex()
    lib = Library(tmp_path / "data", index, piece_chars=100, section_chars=4000, result_chars=16000)
    yield lib
    lib.close()


def wait(library, job_id):
    library.join()
    return library.job(job_id)


def test_an_upload_is_loaded_and_then_found_by_search(library):
    job_id = library.upload("Limits.txt", b"A token bucket is a rate limiting algorithm.")

    job = wait(library, job_id)

    assert job.status == "done"
    assert job.report["loaded"] == ["Limits"]
    found = library.search("token bucket")
    assert [p.book for p in found] == ["Limits"]


def test_uploads_are_kept_in_the_store_folder(library, tmp_path):
    job_id = library.upload("Limits.txt", b"A token bucket.")
    wait(library, job_id)

    assert (tmp_path / "data" / "uploads" / "Limits.txt").read_bytes() == b"A token bucket."


def test_a_file_without_text_is_done_but_reported(library):
    job = wait(library, library.upload("Blank.txt", b"   "))

    assert job.status == "done"
    assert job.report["without_text"] == ["Blank"]


def test_a_failing_store_marks_the_job_failed(library):
    library._index.broken = True

    job = wait(library, library.upload("Limits.txt", b"A token bucket."))

    assert job.status == "failed"
    assert "down" in job.error


def test_an_unknown_job_is_none(library):
    assert library.job("nope") is None


def test_searching_before_anything_is_loaded_is_unavailable(library):
    with pytest.raises(StoreUnavailable):
        library.search("anything")


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("book.pdf", "book.pdf"),
        ("../../main.pdf", "main.pdf"),
        ("..\\..\\main.txt", "main.txt"),
        ("C:\\Users\\x\\notes.md", "notes.md"),
        ("Designing (2017).PDF", "Designing (2017).PDF"),
    ],
)
def test_upload_names_lose_any_folder_part(given, expected):
    assert safe_name(given) == expected


@pytest.mark.parametrize("given", ["", "..", "notes.docx", "noextension", ".pdf"])
def test_names_the_store_cannot_load_are_refused(given):
    with pytest.raises(ValueError):
        safe_name(given)


def passage(book, page, page_end, text, figure_page=None):
    return Passage(book, 2017, page, page_end, 0.03, text, figure_page)


def test_the_prompt_numbers_each_passage_and_asks_for_citations():
    prompt = context_prompt(
        "What is a token bucket?",
        [passage("Limits", 4, 5, "A token bucket refills."), passage("Trees", 9, 9, "B")],
    )

    assert "[1] Limits (2017), PDF pages 4-5:\nA token bucket refills." in prompt
    assert "[2] Trees (2017), PDF page 9:\nB" in prompt
    assert "cite" in prompt.lower()
    assert prompt.rstrip().endswith("What is a token bucket?")


def test_without_passages_the_prompt_is_the_question():
    assert context_prompt("Hello?", []) == "Hello?"


def test_sources_match_the_numbers_in_the_prompt():
    found = [passage("Limits", 4, 5, "text", figure_page=5)]

    assert sources(found) == [
        {"n": 1, "book": "Limits", "year": 2017, "page": 4, "page_end": 5, "figure_page": 5}
    ]


def test_a_year_already_in_the_book_name_is_not_repeated():
    prompt = context_prompt("q", [passage("Patterns (2017)", 3, 3, "text")])

    assert "[1] Patterns (2017), PDF page 3:" in prompt
