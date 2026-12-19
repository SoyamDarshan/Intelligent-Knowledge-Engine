"""Qdrant connection settings (QDRANT_HOST, QDRANT_PORT, QDRANT_COLLECTION)."""

from pydantic import Field
from pydantic_settings import SettingsConfigDict

from app.core.settings.base import SettingsBase


class VectorStoreSettings(SettingsBase):
    model_config = SettingsConfigDict(env_prefix="QDRANT_")

    host: str = "qdrant"
    port: int = Field(default=6333, ge=1, le=65535)
    collection: str = "documents"
