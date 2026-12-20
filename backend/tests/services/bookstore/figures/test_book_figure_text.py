"""Prompt version 3: the book's text goes with the picture, and the record keeps what was given."""

import json
import sqlite3
from types import SimpleNamespace

import pytest

from app.services.bookstore.catalog import Catalog
from app.services.bookstore.figures.records import FigureRecords
from app.services.bookstore.figures.run import FigureLoader
from app.services.bookstore.ingest import Ingestor
from book_fakes import FakeDescriber, FakeIndex, make_pdf

WORDS = "The cat jumps over a wall and lands softly on its paws while the crowd watches it fall."
ANSWER = (
    "1. KIND: drawing\n   SEEN: a cat\n   BOOK SAYS: the text says it lands softly\n"
    "   PRINTED: none\n   CAPTION: Figure 5.1 A jump."
)


class TextDescriber(FakeDescriber):
    prompt_version = "v3"

    def version_for(self, context):
        return "v3" if context and context.usable else "v2"


class ConfirmingDescriber(TextDescriber):
    """Says NONE with the text, then describes the page without it."""

    def describe(self, png, context=None):
        answer = super().describe(png, context)
        if answer == "NONE":
            self.used_version = "v2"
            return super().describe(png, None) if self.answers else ANSWER
        return answer


def open_shelf(tmp_path, pages):
    folder = tmp_path / "books"
    folder.mkdir()
    make_pdf(folder / "Cats.pdf", pages)
    catalog = Catalog(tmp_path / "data" / "books.db")
    index = FakeIndex()
    Ingestor(catalog, index, 100).run([folder])
    return SimpleNamespace(catalog=catalog, index=index)


@pytest.fixture
def shelf(tmp_path):
    shelf = open_shelf(tmp_path, [("Intro words.", False), (f"Figure 5.1 A jump.\n{WORDS}", True)])
    yield shelf
    shelf.catalog.close()


@pytest.fixture
def bare(tmp_path):
    shelf = open_shelf(tmp_path, [("Only a few.", True)])  # one page, almost no words
    yield shelf
    shelf.catalog.close()


def row(shelf, page):
    return shelf.catalog._db.execute(
        "SELECT prompt_version, reason, given_text, text_source, visual FROM figures "
        "WHERE page = ?",
        (page,),
    ).fetchone()


def test_the_text_given_and_where_it_came_from_are_stored_with_the_description(shelf):
    describer = TextDescriber([ANSWER])
    FigureLoader(shelf.catalog, shelf.index, describer).run()

    version, reason, given, source, visual = row(shelf, 2)
    assert version == "v3" and reason == ""
    assert "A jump." in given and "crowd watches" in given
    assert json.loads(source)["case"] == "figure-numbers"
    assert json.loads(source)["pages"] == [2]
    assert "[The book text says: the text says it lands softly]" in visual
    assert describer.contexts[0].text == given


def test_a_page_without_usable_text_falls_back_to_version_two_and_says_so(bare):
    FigureLoader(bare.catalog, bare.index, TextDescriber([ANSWER])).run()

    version, reason, given, source, _ = row(bare, 1)
    assert version == "v2" and given is None
    assert reason.startswith("no usable page text") and reason.endswith("described with v2")
    assert json.loads(source)["case"] == "none"


def test_version_two_is_given_no_text(shelf):
    describer = FakeDescriber([ANSWER])
    FigureLoader(shelf.catalog, shelf.index, describer).run()
    assert describer.contexts == [None]
    assert row(shelf, 2)[2:4] == (None, None)


def test_a_table_made_before_version_three_gets_the_two_columns():
    db = sqlite3.connect(":memory:")
    db.execute(
        "CREATE TABLE figures (id INTEGER PRIMARY KEY, book_id INTEGER, page INTEGER, "
        "idx INTEGER DEFAULT 0, status TEXT, reason TEXT DEFAULT '', bbox TEXT, crop_path TEXT, "
        "number TEXT, caption TEXT, labels TEXT, visual TEXT, context TEXT, refers_to TEXT, "
        "model TEXT, prompt_version TEXT, render_dpi INTEGER, made_at TEXT, piece_id INTEGER)"
    )
    FigureRecords(db)
    FigureRecords(db)  # opening again changes nothing
    names = [r[1] for r in db.execute("PRAGMA table_info(figures)")]
    assert names.count("given_text") == 1 and names.count("text_source") == 1


def test_a_page_the_text_version_called_empty_but_version_two_described_says_so(shelf):
    FigureLoader(shelf.catalog, shelf.index, ConfirmingDescriber(["NONE", ANSWER])).run()

    version, reason, given, _, visual = row(shelf, 2)
    assert version == "v2" and "the text version said no picture" in reason
    assert given is not None and visual.startswith("drawing: a cat")
