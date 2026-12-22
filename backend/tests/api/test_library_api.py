import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

import main
from app.core.settings import settings
from app.services.bookstore.catalog import Catalog


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings.books, "data_dir", tmp_path)
    pdf = tmp_path / "one.pdf"
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), "Faults and failures")
        document.save(pdf)
    text = tmp_path / "two.txt"
    text.write_text("plain", encoding="utf-8")
    catalog = Catalog(tmp_path / "books.db")
    catalog.add(str(pdf), "One", "h1", 2020, 1, [])
    catalog.add(str(text), "Two", "h2", None, 1, [])
    catalog.close()
    return TestClient(main.app)


def test_books_are_listed_by_name(client):
    assert client.get("/api/library/books").json() == {"books": ["One", "Two"]}


def test_a_pdf_page_comes_back_as_an_image(client):
    response = client.get("/api/library/page", params={"book": "One", "page": 1})
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


@pytest.mark.parametrize(("book", "page"), [("One", 2), ("One", 0), ("Two", 1), ("Three", 1)])
def test_there_is_no_image_for_a_missing_page_or_a_book_without_pages(client, book, page):
    assert client.get("/api/library/page", params={"book": book, "page": page}).status_code == 404


def test_a_mark_is_kept_outside_the_repository(client, tmp_path):
    mark = {"question": "q", "answer": "a", "mark": "partly", "sources": [{"n": 1}]}
    assert client.post("/api/library/marks", json=mark).status_code == 204
    saved = json.loads((tmp_path / "marks.jsonl").read_text(encoding="utf-8"))
    assert saved.items() >= mark.items()
    assert saved["at"]


def test_an_unknown_mark_is_refused(client):
    mark = {"question": "q", "answer": "a", "mark": "maybe", "sources": []}
    assert client.post("/api/library/marks", json=mark).status_code == 422
