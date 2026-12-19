"""Chunking settings (CHUNKING_STRATEGY, CHUNKING_MAX_CHARS, CHUNKING_OVERLAP_CHARS)."""

from typing import Literal, get_args

from pydantic import Field, model_validator
from pydantic_settings import SettingsConfigDict

from app.core.settings.base import SettingsBase

ChunkingStrategy = Literal["recursive", "fixed", "section"]
STRATEGY_NAMES: tuple[str, ...] = get_args(ChunkingStrategy)


class ChunkingSettings(SettingsBase):
    model_config = SettingsConfigDict(env_prefix="CHUNKING_")

    strategy: ChunkingStrategy = "recursive"
    max_chars: int = Field(default=4000, ge=1)
    overlap_chars: int = Field(default=200, ge=0)

    @model_validator(mode="after")
    def _overlap_must_be_smaller_than_max(self) -> "ChunkingSettings":
        if self.overlap_chars >= self.max_chars:
            raise ValueError(
                f"overlap_chars ({self.overlap_chars}) must be smaller than max_chars "
                f"({self.max_chars}); lower CHUNKING_OVERLAP_CHARS or raise CHUNKING_MAX_CHARS"
            )
        return self
