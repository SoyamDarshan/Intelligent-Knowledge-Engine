"""Figure descriptions find a page; the page's own text is what comes back."""

import json  # noqa: I001 baseline
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
from test_book_store import FakeIndex

from app.cli import books as cli
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.pages import figure_pages
from app.services.bookstore.figures.run import FigureLoader
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Searcher


class FakeDescriber:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0

    def describe(self, png):
        assert png.startswith(b"\x89PNG")
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def make_pdf(path, pages):
    """``pages`` is a list of (text, has_picture)."""
    doc = pymupdf.open()
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
    picture.clear_with(120)
    for text, has_picture in pages:
        page = doc.new_page()
        page.insert_text((50, 60), text)
        if has_picture:
            page.insert_image(pymupdf.Rect(50, 100, 450, 500), pixmap=picture)
    doc.save(path)


@pytest.fixture
def store(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    make_pdf(folder / "Locks.pdf", [("Intro words.", False), ("The lease section.", True)])
    catalog = Catalog(tmp_path / "data" / "books.db")
    index = FakeIndex()
    Ingestor(catalog, index, 100).run([folder])
    yield SimpleNamespace(catalog=catalog, index=index, folder=folder, data=tmp_path / "data")
    catalog.close()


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
