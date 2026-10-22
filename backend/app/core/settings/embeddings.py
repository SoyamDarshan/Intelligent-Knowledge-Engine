"""Embedding model settings (EMBEDDING_MODEL, EMBEDDING_DIMENSION).

The dimension must match the model. Changing the model means using a new Qdrant
collection, because an existing collection keeps the vector size it was created with.
"""

from pydantic import Field
from pydantic_settings import SettingsConfigDict

from app.core.settings.base import SettingsBase


class EmbeddingSettings(SettingsBase):
    model_config = SettingsConfigDict(env_prefix="EMBEDDING_")

    model: str = "nomic-embed-text"
    dimension: int = Field(default=768, ge=1)
