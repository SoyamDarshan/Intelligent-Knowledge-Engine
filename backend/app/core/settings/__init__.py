"""Application settings: one small module per concern, one ``settings`` object to import.

Other code reads ``settings.vector_store.host`` and the like, and never touches the
environment itself. Importing this package validates the environment, so a bad value (for
example ``CHUNKING_MAX_CHARS=0``) stops the app at startup instead of failing later.
"""

from dataclasses import dataclass, field

from app.core.settings.app import AppSettings
from app.core.settings.books import BooksSettings
from app.core.settings.chunking import ChunkingSettings
from app.core.settings.embeddings import EmbeddingSettings
from app.core.settings.llm import LLMSettings
from app.core.settings.retrieval import RetrievalSettings
from app.core.settings.vector_store import VectorStoreSettings


@dataclass(frozen=True)
class Settings:
    app: AppSettings = field(default_factory=lambda: AppSettings())
    vector_store: VectorStoreSettings = field(default_factory=lambda: VectorStoreSettings())
    embeddings: EmbeddingSettings = field(default_factory=lambda: EmbeddingSettings())
    chunking: ChunkingSettings = field(default_factory=lambda: ChunkingSettings())
    retrieval: RetrievalSettings = field(default_factory=lambda: RetrievalSettings())
    llm: LLMSettings = field(default_factory=lambda: LLMSettings())
    books: BooksSettings = field(default_factory=lambda: BooksSettings())


settings = Settings()

__all__ = ["Settings", "settings"]
