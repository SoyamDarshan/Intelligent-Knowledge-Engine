"""Book store settings (BOOKS_*), used by the command line and the web app alike.

The addresses default to localhost because the commands run on the host while Qdrant runs in
a container; docker-compose sets them for the backend container.
"""

from pathlib import Path  # noqa: I001 baseline

from pydantic import Field
from pydantic_settings import SettingsConfigDict

from app.core.settings.base import SettingsBase


class BooksSettings(SettingsBase):
    model_config = SettingsConfigDict(env_prefix="BOOKS_")

    qdrant_url: str = "http://localhost:6333"
    ollama_url: str = "http://localhost:11434"
    collection: str = "books"
    data_dir: Path = Field(default_factory=lambda: Path.home() / ".ike")
    embedding_model: str = "embeddinggemma"
    embedding_dimension: int = Field(default=768, ge=1)
    piece_chars: int = Field(default=800, ge=100)
    section_chars: int = Field(default=4000, ge=100)
    result_chars: int = Field(default=16000, ge=100)
    min_similarity: float = Field(default=0.4, ge=0.0, le=1.0)
    batch_size: int = Field(default=32, ge=1)
