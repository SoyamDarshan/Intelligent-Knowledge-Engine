"""Figure descriptions find a page; the page's own text is what comes back."""

import json  # noqa: I001 baseline
from pathlib import Path
from types import SimpleNamespace

import pytest
from book_fakes import FakeDescriber

from app.cli import books as cli
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.pages import figure_pages
from app.services.bookstore.figures.run import FigureLoader
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Searcher


def describe(store, *answers):
    describer = FakeDescriber(answers)
    report = FigureLoader(store.catalog, store.index, describer).run()
    return describer, report


def test_only_pages_with_figures_are_candidates(store):
    assert figure_pages(store.folder / "Locks.pdf") == [2]


def test_a_figure_match_returns_the_page_text_not_the_description(store):
    _, report = describe(store, "zebra arrows between boxes")

    found = Searcher(store.catalog, store.index, 4000, 16000).search("zebra")

    assert report.described == 1
    assert [(p.page, p.page_end, p.figure_page) for p in found] == [(2, 2, 2)]
    assert "lease section" in found[0].text and "zebra" not in found[0].text


def test_a_text_match_has_no_figure_page(store):
    found = Searcher(store.catalog, store.index, 4000, 16000).search("intro")

    assert found[0].figure_page is None


def test_text_and_figure_matches_of_one_page_give_one_flagged_passage(store):
    describe(store, "lease zebra")

    found = Searcher(store.catalog, store.index, 4000, 16000).search("lease section zebra")

    assert len([p for p in found if "lease section" in p.text]) == 1
    assert any(p.figure_page == 2 for p in found)


@pytest.mark.parametrize("answer", ["zebra", "NONE"])
def test_a_described_page_is_not_described_again(store, answer):
    describe(store, answer)

    describer, report = describe(store)

    assert describer.calls == 0
    assert (report.described, report.no_figure) == (0, 0)


def test_a_failed_page_is_retried(store):
    _, first = describe(store, ValueError("bad reply"))
    _, second = describe(store, "zebra")

    assert len(first.failed) == 1 and second.described == 1


def test_a_stopped_model_stops_the_run(store):
    with pytest.raises(StoreUnavailable):
        describe(store, StoreUnavailable("down"))


def test_removing_a_book_forgets_its_figures(store):
    describe(store, "zebra")
    ingestor = Ingestor(store.catalog, store.index, 100)

    ingestor.remove("Locks")
    ingestor.run([store.folder])
    describer, report = describe(store, "zebra")

    assert describer.calls == 1 and report.described == 1


def test_ingest_after_figures_changes_nothing(store):
    describe(store, "zebra")

    report = Ingestor(store.catalog, store.index, 100).run([store.folder])

    assert report.skipped == ["Locks"] and report.loaded == []


def test_page_image_saves_a_png(monkeypatch, store, capsys):
    config = SimpleNamespace(data_dir=store.data)
    monkeypatch.setattr(cli, "settings", SimpleNamespace(books=config))

    code = cli.main(["page-image", "Locks", "2"])
    saved = json.loads(capsys.readouterr().out)

    assert code == 0 and saved["page"] == 2
    assert Path(saved["image"]).read_bytes()[:4] == b"\x89PNG"
    assert cli.main(["page-image", "Locks", "9"]) == 2
