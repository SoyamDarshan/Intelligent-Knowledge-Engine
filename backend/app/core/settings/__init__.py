"""Application settings: one small module per concern, one ``settings`` object to import.

Other code reads ``settings.books.qdrant_url`` and the like, and never touches the
environment itself. Importing this package validates the environment, so a bad value (for
example ``BOOKS_PIECE_CHARS=0``) stops the app at startup instead of failing later.
"""

from dataclasses import dataclass, field

from app.core.settings.app import AppSettings
from app.core.settings.books import BooksSettings
from app.core.settings.llm import LLMSettings


@dataclass(frozen=True)
class Settings:
    app: AppSettings = field(default_factory=lambda: AppSettings())
    llm: LLMSettings = field(default_factory=lambda: LLMSettings())
    books: BooksSettings = field(default_factory=lambda: BooksSettings())


settings = Settings()

__all__ = ["Settings", "settings"]
