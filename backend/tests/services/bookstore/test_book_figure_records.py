"""The figures table: backfill of old stores, new rows, redo, and what must not change."""

import json
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from app.cli import books as cli
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.run import FigureLoader, Redo
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Searcher
from book_fakes import FakeDescriber, make_pdf

V2 = (
    "1. KIND: drawing\n   SEEN: {seen}\n   PRINTED: none\n   CAPTION: Figure 3.1 A caption.\n"
    "   NEARBY: the text says the nearby thing"
)


def v2(seen):
    return V2.format(seen=seen)


def book_id(store):
    return store.catalog.books()[0].id


def legacy(store, text="old zebra"):
    """A page described by the old code: a piece and a figure_pages row, no figures row."""
    vector = store.index.embed("Locks", [text])[0]
    piece = store.catalog.add_figure(book_id(store), 2, text, vector)
    store.index.add(book_id(store), [piece], [vector])
    store.catalog.add_figure(book_id(store), 1, None, None)  # page 1 judged no figure
    store.catalog._db.execute("DELETE FROM figures")  # an old store never had the table's rows
    store.catalog._db.commit()
    return piece


def rows(store):
    db = store.catalog._db
    return db.execute(
        "SELECT page, status, prompt_version, model, piece_id FROM figures ORDER BY page"
    ).fetchall()


def figure_pieces(store):
    db = store.catalog._db
    return db.execute("SELECT id, page, text FROM pieces WHERE position < 0 ORDER BY id").fetchall()


def loader(store, *answers, version="v2"):
    describer = FakeDescriber(answers)
    describer.prompt_version = version
    return describer, FigureLoader(store.catalog, store.index, describer)


def test_backfill_makes_one_legacy_row_per_old_page_and_changes_nothing_else(store):
    legacy(store)
    pieces_before = store.catalog._db.execute("SELECT * FROM pieces").fetchall()
    points_before = dict(store.index.points)

    first = store.catalog.figures.backfill()
    second = store.catalog.figures.backfill()

    assert (first, second) == (2, 0)
    assert rows(store) == [(1, "no_figure", "v1", None, None), (2, "described", "v1", None, 3)]
    assert store.catalog._db.execute("SELECT * FROM pieces").fetchall() == pieces_before
    assert store.index.points == points_before
    assert len(figure_pieces(store)) == 1


def test_search_is_the_same_before_and_after_the_backfill(store):
    legacy(store)
    searcher = Searcher(store.catalog, store.index, 4000, 16000)
    before = [asdict(p) for p in searcher.search("old zebra")]

    store.catalog.figures.backfill()
    after = [asdict(p) for p in searcher.search("old zebra")]

    assert before == after and before[0]["figure_page"] == 2


def test_a_new_row_keeps_the_fields_apart_and_records_how_it_was_made(store):
    _, run = loader(store, v2("a cat on a lock"))

    report = run.run()

    assert report.described == 1
    row = store.catalog._db.execute(
        "SELECT status, visual, labels, caption, number, context, model, prompt_version,"
        " render_dpi, made_at, piece_id, idx, bbox FROM figures"
    ).fetchone()
    assert row[:6] == ("described", "drawing: a cat on a lock", None, "Figure 3.1 A caption.", "3.1",
                       "the text says the nearby thing")  # fmt: skip
    assert row[6:9] == ("fake-vision", "v2", 110) and row[9] and row[10] is not None
    assert (row[11], row[12]) == (0, None)
    text = figure_pieces(store)[0][2]
    assert text == "drawing: a cat on a lock" and "nearby" not in text


def test_a_vague_none_answer_is_a_failed_row_not_a_description_and_is_retried(store):
    _, run = loader(store, "NONE of this is clear, but there is a box.", v2("a box"))

    first = run.run()
    status_after_first = rows(store)
    second = run.run()

    assert (first.described, first.no_figure, len(first.failed)) == (0, 0, 1)
    assert status_after_first == [(2, "failed", "v2", "fake-vision", None)]
    assert second.described == 1 and rows(store)[0][1] == "described"


def test_a_failed_embedding_keeps_the_description_for_the_next_run(store):
    describer, run = loader(store, v2("a lock"))
    store.index.broken = True

    with pytest.raises(StoreUnavailable):
        run.run()
    assert rows(store)[0][1:] == ("described", "v2", "fake-vision", None)
    assert figure_pieces(store) == []

    store.index.broken = False
    again, run = loader(store)  # no answers left: the model must not be called
    report = run.run()

    assert again.calls == 0 and report.described == 1
    assert len(figure_pieces(store)) == 1 and rows(store)[0][4] is not None
    assert store.index.count(book_id(store)) == len(figure_pieces(store)) + len(
        store.catalog.span(book_id(store), 0, 10**6)
    )


def test_redo_by_page_replaces_the_description_in_sqlite_and_qdrant(store):
    legacy(store)
    _, run = loader(store, v2("a new red lock"))

    report = run.run(redo=Redo(pages=(2,)))

    assert (report.backfilled, report.redone, report.described) == (2, 1, 1)
    assert [p[1] for p in figure_pieces(store)] == [2]
    assert "red lock" in figure_pieces(store)[0][2] and "zebra" not in figure_pieces(store)[0][2]
    assert "old zebra" not in [t for _, t in store.index.points.values()]
    assert [t for _, t in store.index.points.values()].count("drawing: a new red lock") == 1
    assert store.catalog.keyword_search("zebra", 5, None) == []
    assert rows(store)[1][1:4] == ("described", "v2", "fake-vision")


def test_redo_old_prompt_touches_only_older_pages(store):
    legacy(store)
    store.catalog.figures.backfill()
    _, run = loader(store, v2("first"), v2("second"))
    run.run(redo=Redo(pages=(2,)))  # page 2 is now v2

    describer, run = loader(store, v2("never"))
    report = run.run(redo=Redo(older_prompt=True))

    assert describer.calls == 0 and report.redone == 0  # page 1 is no_figure, page 2 current
    assert report.described == 0


def test_redo_no_figure_pages_can_turn_into_descriptions(store):
    legacy(store)
    _, run = loader(store, v2("a surprise picture"))

    report = run.run(redo=Redo(no_figure=True))

    assert (report.redone, report.described) == (1, 1)
    assert sorted(p[1] for p in figure_pieces(store)) == [1, 2]
    assert store.catalog.figure_pages_seen(book_id(store)) == {1, 2}


def test_redo_may_find_that_a_described_page_has_no_figure(store):
    old = legacy(store)
    _, run = loader(store, "NONE")

    report = run.run(redo=Redo(pages=(2,)))

    assert report.no_figure == 1 and figure_pieces(store) == []
    assert (
        old not in store.index.points
        or store.index.points[old][1] != "old zebra"
        and rows(store)[1][1] == "no_figure"
    )


def test_a_failed_redo_leaves_the_old_description_alone(store):
    old = legacy(store)
    _, run = loader(store, "NONE, I think")

    report = run.run(redo=Redo(pages=(2,)))

    assert len(report.failed) == 1
    assert old in store.index.points and figure_pieces(store)[0][2] == "old zebra"
    assert rows(store)[1][1] == "described"


def test_a_changed_book_reports_the_figure_records_it_loses(store):
    _, run = loader(store, v2("a lock"))
    run.run()
    make_pdf(store.folder / "Locks.pdf", [("Intro words changed.", False), ("Other.", True)])
    ingestor = Ingestor(store.catalog, store.index, 100)

    report = ingestor.run([store.folder])

    assert report.loaded == ["Locks"]
    assert ingestor.figure_records_dropped == {"Locks": 1}
    assert store.catalog.figures.count(book_id(store)) == 0


def test_cli_adds_the_dropped_key_only_when_something_was_dropped():
    quiet = SimpleNamespace(figure_records_dropped={})
    loud = SimpleNamespace(figure_records_dropped={"Locks": 3})

    assert cli._dropped(quiet) == {}
    assert cli._dropped(loud) == {"figure_records_dropped": {"Locks": 3}}


def test_cli_backfill_only_needs_no_model_and_redo_pages_needs_a_book(monkeypatch, store, capsys):
    legacy(store)
    config = SimpleNamespace(data_dir=store.data)
    monkeypatch.setattr(cli, "settings", SimpleNamespace(books=config))

    assert cli.main(["figures", "--backfill-only"]) == 0
    assert json.loads(capsys.readouterr().out) == {"backfilled": 2}
    assert cli.main(["figures", "--redo-pages", "2"]) == 2


def test_page_image_output_has_exactly_its_old_keys(monkeypatch, store, capsys):
    monkeypatch.setattr(
        cli, "settings", SimpleNamespace(books=SimpleNamespace(data_dir=store.data))
    )

    assert cli.main(["page-image", "Locks", "2"]) == 0
    assert list(json.loads(capsys.readouterr().out)) == ["book", "page", "image"]
