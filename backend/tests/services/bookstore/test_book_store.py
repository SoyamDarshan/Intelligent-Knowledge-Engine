"""Ingest and search end to end on text files, with an in-memory vector index."""

import json
from types import SimpleNamespace

import pytest

from app.cli import books as cli
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import BookNotFound, StoreUnavailable
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Searcher


class FakeIndex:
    """Ranks by shared words, standing in for meaning."""

    model = "fake"

    def __init__(self):
        self.texts = []
        self.points = {}
        self.created = False
        self.broken = False

    def exists(self):
        return self.created

    def ensure(self):
        self.created = True

    def embed(self, title, texts):
        if self.broken:
            raise StoreUnavailable("down")
        first = len(self.texts)
        self.texts.extend(texts)
        return [[float(first + n)] for n in range(len(texts))]

    def add(self, book_id, ids, vectors):
        for point, vector in zip(ids, vectors, strict=True):
            self.points[point] = (book_id, self.texts[int(vector[0])])

    def delete_book(self, book_id):
        self.points = {i: v for i, v in self.points.items() if v[0] != book_id}

    def count(self, book_id):
        return sum(1 for b, _ in self.points.values() if b == book_id)

    def search(self, query, limit, book_ids):
        words = set(query.lower().split())
        scored = [
            (i, len(words & set(text.lower().split())))
            for i, (book, text) in self.points.items()
            if book_ids is None or book in book_ids
        ]
        return sorted((s for s in scored if s[1]), key=lambda s: -s[1])[:limit]


@pytest.fixture
def library(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "Limits.txt").write_text(
        "A token bucket is a rate limiting algorithm.\n\n" * 12, encoding="utf-8"
    )
    (folder / "Trees.md").write_text("A btree keeps keys sorted.", encoding="utf-8")
    (folder / "Scan.txt").write_text("   ", encoding="utf-8")
    (folder / "picture.png").write_bytes(b"x")
    return folder


@pytest.fixture
def catalog(tmp_path):
    store = Catalog(tmp_path / "data" / "books.db")
    yield store
    store.close()


def ingest(catalog, index, folder):
    return Ingestor(catalog, index, 100).run([folder])


def searcher(catalog, index, section_chars=4000):
    return Searcher(catalog, index, section_chars, 16000)


def test_second_run_adds_nothing_and_still_names_books_without_text(catalog, library):
    index = FakeIndex()

    first = ingest(catalog, index, library)
    second = ingest(catalog, index, library)

    assert first.loaded == ["Limits", "Trees"]
    assert first.without_text == ["Scan"]
    assert second.loaded == [] and second.passages_added == 0
    assert second.skipped == ["Limits", "Trees"]
    assert second.without_text == ["Scan"]


def test_changed_file_replaces_its_passages(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)
    (library / "Trees.md").write_text("A heap is partly ordered.", encoding="utf-8")

    report = ingest(catalog, index, library)

    assert report.loaded == ["Trees"]
    texts = [text for _, text in index.points.values()]
    assert any("heap" in t for t in texts) and not any("btree" in t for t in texts)
    assert catalog.keyword_search("btree", 5, None) == []


def test_lost_vectors_are_restored_without_embedding_again(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)
    lost, index.points = index.points, {}
    embedded = len(index.texts)

    report = ingest(catalog, index, library)

    assert report.passages_added == 0 and len(index.texts) == embedded
    assert index.points == lost


def test_another_model_is_refused_rather_than_mixed(catalog, library):
    ingest(catalog, FakeIndex(), library)
    other = FakeIndex()
    other.model = "other"

    with pytest.raises(StoreUnavailable):
        ingest(catalog, other, library)


def test_a_store_failure_leaves_no_half_loaded_book(catalog, library):
    index = FakeIndex()
    index.broken = True

    with pytest.raises(StoreUnavailable):
        ingest(catalog, index, library)

    assert all(book.passages == 0 for book in catalog.books())


def test_search_returns_whole_sections_without_repeats(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)

    found = searcher(catalog, index).search("rate limiting algorithm")

    assert found[0].book == "Limits" and found[0].page == 1
    assert found[0].text.count("token bucket") > 1
    assert len([p for p in found if p.book == "Limits"]) <= 2


def test_section_over_the_cap_returns_the_matching_part(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)

    found = searcher(catalog, index, section_chars=100).search("token bucket", limit=1)

    assert len(found[0].text) <= 101


def test_book_filter_and_no_match(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)
    search = searcher(catalog, index).search

    assert {p.book for p in search("keys rate", book="tre")} == {"Trees"}
    assert search("rate", book="nothing") == []
    assert search("zebra") == []


def test_searching_an_empty_store_is_unavailable_not_empty(catalog):
    with pytest.raises(StoreUnavailable):
        searcher(catalog, FakeIndex()).search("anything")


def test_command_output_and_exit_codes(monkeypatch, tmp_path, library, capsys):
    index = FakeIndex()
    config = cli.settings.books.model_copy(update={"data_dir": tmp_path / "cli"})
    fake = SimpleNamespace(books=config)
    monkeypatch.setattr(cli, "settings", fake)
    monkeypatch.setattr(cli, "VectorIndex", lambda *args: index)

    assert cli.main(["search", "x"]) == cli.UNAVAILABLE
    assert capsys.readouterr().out == ""
    assert cli.main(["ingest", str(tmp_path / "missing")]) == cli.USAGE
    assert cli.main(["ingest", str(library)]) == cli.OK
    capsys.readouterr()
    assert cli.main(["search", "token bucket", "--limit", "1"]) == cli.OK
    [passage] = json.loads(capsys.readouterr().out)
    assert list(passage) == ["book", "year", "page", "page_end", "score", "text", "figure_page"]
    assert cli.main(["books"]) == cli.OK
    assert [b["book"] for b in json.loads(capsys.readouterr().out)] == ["Limits", "Scan", "Trees"]
    with pytest.raises(SystemExit) as stop:
        cli.main(["search", "x", "--limit", "11"])
    assert stop.value.code == cli.USAGE


def test_remove_takes_a_book_out_but_keeps_the_file(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)

    gone = Ingestor(catalog, index, 100).remove("trees")

    assert gone.name == "Trees" and (library / "Trees.md").exists()
    assert not any("btree" in text for _, text in index.points.values())
    assert catalog.keyword_search("btree", 5, None) == []
    with pytest.raises(BookNotFound):
        Ingestor(catalog, index, 100).remove("Tre")


def test_update_replaces_a_book_only_when_the_new_one_has_text(catalog, library, tmp_path):
    index = FakeIndex()
    ingest(catalog, index, library)
    ingestor = Ingestor(catalog, index, 100)
    empty = tmp_path / "Empty.txt"
    empty.write_text(" ", encoding="utf-8")
    newer = tmp_path / "Trees 2nd.txt"
    newer.write_text("A B plus tree links its leaves.", encoding="utf-8")

    assert ingestor.update("Trees", empty)[1] is None
    assert "Trees" in [b.name for b in catalog.books()]

    report, removed = ingestor.update("Trees", newer)

    assert report.loaded == ["Trees 2nd"] and removed == "Trees"
    names = [b.name for b in catalog.books()]
    assert "Trees" not in names and "Trees 2nd" in names


def test_removed_text_does_not_linger_in_the_database_file(catalog, library, tmp_path):
    index = FakeIndex()
    ingest(catalog, index, library)

    Ingestor(catalog, index, 100).remove("Trees")

    assert b"btree" not in (tmp_path / "data" / "books.db").read_bytes()


def test_ingest_reports_books_whose_file_is_gone_and_keeps_them(catalog, library):
    index = FakeIndex()
    ingest(catalog, index, library)
    (library / "Trees.md").unlink()

    report = ingest(catalog, index, library)

    assert [m["book"] for m in report.missing_files] == ["Trees"]
    assert "Trees" in [b.name for b in catalog.books()]
