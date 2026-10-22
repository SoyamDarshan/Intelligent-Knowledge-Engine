"""Retrieval settings (RETRIEVAL_LIMIT, RETRIEVAL_SCORE_THRESHOLD, RETRIEVAL_EXPAND_SECTION)."""

from pydantic import Field
from pydantic_settings import SettingsConfigDict

from app.core.settings.base import SettingsBase


class RetrievalSettings(SettingsBase):
    model_config = SettingsConfigDict(env_prefix="RETRIEVAL_")

    limit: int = Field(default=5, ge=1)
    score_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    expand_section: bool = False
