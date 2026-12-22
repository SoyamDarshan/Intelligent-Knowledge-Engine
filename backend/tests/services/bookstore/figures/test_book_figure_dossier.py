"""Version 4 figure records: exact pointing text, a saved picture, a label; old text kept."""

import json
import sqlite3
from types import SimpleNamespace
from typing import Any

import pytest

from app.cli import books as cli
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import BookNotFound
from app.services.bookstore.figures.records import FigureRecords
from app.services.bookstore.figures.run import FigureLoader, Redo
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Searcher
from book_fakes import FakeDescriber, FakeIndex, make_pdf

WORDS = "The animator draws the cat as it jumps over the wall and lands on its paws today."
CAPTION = "Figure 5.1 A jump of the cat."
NAMING = "In Fig. 5.1 the legs fold before the body."
LABEL = "PICTURES: 1\nKIND: drawing\nNUMBER: Figure 5.1\nPRINTED: LEGS"


class RecordDescriber(FakeDescriber):
    prompt_version = "v4"
    used_version = "v4"


@pytest.fixture
def shelf(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    make_pdf(
        folder / "Cats.pdf",
        [(WORDS, False), (f"{CAPTION} {WORDS}", True), (f"{NAMING} {WORDS}", False)],
    )
    catalog = Catalog(tmp_path / "data" / "books.db")
    index = FakeIndex()
    Ingestor(catalog, index, 100).run([folder])
    yield SimpleNamespace(catalog=catalog, index=index, data=tmp_path / "data")
    catalog.close()


def run(shelf, *answers, redo=None):
    describer = RecordDescriber(answers)
    FigureLoader(shelf.catalog, shelf.index, describer).run(None, redo)
    return describer


def view(shelf, page=2):
    book = shelf.catalog.books()[0]
    return shelf.catalog.figures.view(book.name, book.id, page, shelf.catalog.data_dir)


def test_a_record_holds_the_exact_text_the_picture_and_a_marked_label(shelf):
    run(shelf, LABEL)
    record = view(shelf)

    texts = {(t["page"], t["kind"]): t["text"] for t in record["pointing_text"]}
    assert texts[(2, "caption")] == CAPTION
    assert texts[(3, "names-the-figure")] == NAMING
    assert texts[(2, "nearby text")].startswith(CAPTION)
    assert record["flags"] == [] and record["pdf_page"] == 2
    assert record["label"] == {
        "pictures": 1, "kind": "drawing", "number": "Figure 5.1", "printed": "LEGS",
        "note": "label for finding the page, not evidence",
    }  # fmt: skip
    assert (shelf.data / record["image"].split("data")[-1].lstrip("\\/")).is_file()
    assert record["crop_note"].startswith("whole page") and record["crops"] == []
    assert record["made_with"] == {"model": "fake-vision", "prompt_version": "v4", "dpi": 130}


def test_the_embedded_text_is_the_pointing_text_and_the_label_not_a_description(shelf):
    run(shelf, LABEL)
    text = shelf.catalog._db.execute("SELECT text FROM pieces WHERE position < 0").fetchone()[0]

    assert CAPTION in text and NAMING in text
    assert "label for finding the page, not evidence: 1 picture; drawing; Figure 5.1" in text
    assert text == shelf.catalog._db.execute("SELECT search_text FROM figures").fetchone()[0]


def test_a_page_with_no_pointing_text_is_flagged_and_embeds_its_own_words(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    make_pdf(folder / "Plain.pdf", [(WORDS * 2, True)])
    catalog = Catalog(tmp_path / "data" / "books.db")
    index = FakeIndex()
    Ingestor(catalog, index, 100).run([folder])
    FigureLoader(catalog, index, RecordDescriber([LABEL])).run()
    book = catalog.books()[0]
    record: Any = catalog.figures.view(book.name, book.id, 1, catalog.data_dir)

    assert record["flags"] == ["no_pointing_text"]
    text = catalog._db.execute("SELECT text FROM pieces WHERE position < 0").fetchone()[0]
    assert text.startswith("nearby text") and "label for finding the page" in text
    catalog.close()


def test_an_old_description_stays_in_the_row_when_the_record_is_made(shelf):
    old = "drawing: a cat on a wall"
    db = shelf.catalog._db
    book = shelf.catalog.books()[0]
    vector = shelf.index.embed("Cats", [old])[0]
    piece = shelf.catalog.add_figure(book.id, 2, old, vector)
    shelf.index.add(book.id, [piece], [vector])
    shelf.catalog.figures.backfill()

    run(shelf, LABEL, redo=Redo(older_prompt=True))

    assert db.execute("SELECT visual, prompt_version FROM figures WHERE idx = 0").fetchone() == (
        old,
        "v4",
    )
    assert view(shelf)["old_description"] == old
    texts = [r[0] for r in db.execute("SELECT text FROM pieces WHERE position < 0")]
    assert len(texts) == 1 and old not in texts[0]  # one searchable piece, the new text


def test_the_migration_can_run_again_and_adds_the_new_columns_once():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE figures (id INTEGER PRIMARY KEY, book_id INTEGER, page INTEGER,"
               " idx INTEGER DEFAULT 0, status TEXT, reason TEXT DEFAULT '', visual TEXT)")  # fmt: skip
    for _ in range(3):
        FigureRecords(db)
    names = [r[1] for r in db.execute("PRAGMA table_info(figures)")]
    for column in ("label", "flags", "printed_page", "crop_note", "search_text", "given_text"):
        assert names.count(column) == 1
    assert db.execute("SELECT COUNT(*) FROM figure_text").fetchone() == (0,)


def test_a_figure_hit_returns_the_record_and_other_hits_are_unchanged(shelf):
    run(shelf, LABEL)
    searcher = Searcher(shelf.catalog, shelf.index, 4000, 16000)
    hit = [p for p in searcher.search("legs fold before") if p.figure_page == 2][0]

    figure: Any = hit.figure
    assert figure["pdf_page"] == 2 and figure["pointing_text"][0]["text"] == CAPTION
    assert cli._hit(hit)["figure"] == figure
    plain = [p for p in searcher.search("animator") if p.figure is None]
    assert plain and "figure" not in cli._hit(plain[0])


def test_the_figure_command_returns_the_record_or_says_what_exists(shelf):
    run(shelf, LABEL)
    found: Any = cli._figure(shelf.catalog, "cats", 2)
    assert found["label"]["note"].startswith("label for finding") and found["printed_page"] is None

    with pytest.raises(
        BookNotFound, match=r"no figure record for page 3 of Cats; pages with records: 2"
    ):
        cli._figure(shelf.catalog, "Cats", 3)
    with pytest.raises(BookNotFound, match=r"no book matches 'Cat'.*close names: Cats"):
        cli._figure(shelf.catalog, "Cat", 2)


def test_none_and_a_failed_label_write_no_picture_and_no_text(shelf):
    done = run(shelf, "NONE").calls
    row = shelf.catalog._db.execute("SELECT status, crop_path FROM figures").fetchone()
    assert (done, row) == (1, ("no_figure", None))
    assert not (shelf.data / "figures").exists()

    shelf.catalog._db.execute("DELETE FROM figures")
    shelf.catalog._db.execute("DELETE FROM figure_pages")
    shelf.catalog._db.commit()
    run(shelf, "A cat jumps.")
    assert shelf.catalog._db.execute("SELECT status FROM figures").fetchone() == ("failed",)


def test_removing_a_book_deletes_its_pictures_and_text_pieces(shelf):
    run(shelf, LABEL)
    book = shelf.catalog.books()[0]
    folder = shelf.data / "figures" / str(book.id)
    assert folder.is_dir()

    shelf.catalog.remove(book.path)

    assert not folder.exists()
    assert shelf.catalog._db.execute("SELECT COUNT(*) FROM figure_text").fetchone() == (0,)


def test_the_record_is_json_ready(shelf):
    run(shelf, LABEL)
    json.dumps(view(shelf))
