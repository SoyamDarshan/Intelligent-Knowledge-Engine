"""Chooses the chunking strategy named in the settings."""

from collections.abc import Callable

from app.core.settings.chunking import ChunkingSettings
from app.services.chunking.base import Chunker, ChunkingError
from app.services.chunking.fixed import FixedChunker
from app.services.chunking.recursive import RecursiveChunker
from app.services.chunking.section import SectionChunker

# To add a strategy: write its module, add it here, and add its name to ChunkingStrategy in
# app/core/settings/chunking.py. A test fails if the two lists disagree.
_STRATEGIES: dict[str, Callable[[int, int], Chunker]] = {
    "recursive": RecursiveChunker,
    "fixed": FixedChunker,
    "section": SectionChunker,
}


def strategy_names() -> tuple[str, ...]:
    return tuple(_STRATEGIES)


def get_chunker(config: ChunkingSettings) -> Chunker:
    """Build the chunker for ``config.strategy`` with its size and overlap."""
    factory = _STRATEGIES.get(config.strategy)
    if factory is None:
        raise ChunkingError(
            f"unknown chunking strategy {config.strategy!r}; "
            f"choose one of: {', '.join(_STRATEGIES)}"
        )
    return factory(config.max_chars, config.overlap_chars)
