"""Fakes shared by the book store, library and API tests."""

import pymupdf

from app.services.bookstore.errors import StoreUnavailable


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

    def delete_points(self, ids):
        for point in ids:
            self.points.pop(point, None)

    def delete_book(self, book_id):
        self.points = {i: v for i, v in self.points.items() if v[0] != book_id}

    def count(self, book_id):
        return sum(1 for b, _ in self.points.values() if b == book_id)

    def search(self, query: str, limit: int, book_ids: list[int] | None) -> list[tuple[int, float]]:
        words = set(query.lower().split())
        scored = [
            (i, float(len(words & set(text.lower().split()))))
            for i, (book, text) in self.points.items()
            if book_ids is None or book in book_ids
        ]
        return sorted((s for s in scored if s[1]), key=lambda s: -s[1])[:limit]


class FakeDescriber:
    model = "fake-vision"
    prompt_version = "v2"
    used_version = "v2"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0
        self.contexts = []

    def version_for(self, context):
        return self.prompt_version

    def describe(self, png, context=None):
        self.contexts.append(context)
        self.used_version = self.version_for(context)
        if not png.startswith(b"\x89PNG"):
            raise ValueError("the describer was not given a PNG")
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
