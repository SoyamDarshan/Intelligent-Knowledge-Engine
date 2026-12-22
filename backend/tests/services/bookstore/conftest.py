"""The store fixture shared by the figure tests: one two-page PDF, loaded, not yet described."""

from types import SimpleNamespace

import pytest

from app.services.bookstore.catalog import Catalog
from app.services.bookstore.ingest import Ingestor
from book_fakes import FakeIndex, make_pdf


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
