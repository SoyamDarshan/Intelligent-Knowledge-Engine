"""Fakes shared by the book store, library and API tests."""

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
