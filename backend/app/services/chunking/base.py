"""Types shared by every chunking strategy."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


class ChunkingError(ValueError):
    """Chunking is misconfigured, for example an unknown strategy name."""


@dataclass(frozen=True)
class Document:
    """Text to be chunked, with where it came from."""

    text: str
    source: str
    page: int = 0


@dataclass(frozen=True)
class Chunk:
    """A piece of a document, tagged with the section it belongs to.

    ``section_id`` is deterministic (``<source>:p<page>:s<ordinal>``) so the same input
    always produces the same ids. ``chunk_index`` counts from 0 within the section.
    """

    text: str
    source: str
    page: int
    section_id: str
    heading: str
    chunk_index: int


class Chunker(Protocol):
    def chunk(self, document: Document) -> list[Chunk]: ...


def check_sizes(max_chars: int, overlap_chars: int) -> None:
    """Reject sizes no strategy can honour; the same rule the settings enforce."""
    if max_chars < 1 or not 0 <= overlap_chars < max_chars:
        raise ValueError("need max_chars >= 1 and 0 <= overlap_chars < max_chars")


def section_id(document: Document, ordinal: int) -> str:
    return f"{document.source}:p{document.page}:s{ordinal}"


def unstructured_chunks(document: Document, texts: Iterable[str]) -> list[Chunk]:
    """Chunks for a strategy that sees no structure: the whole page is one section."""
    sid = section_id(document, 0)
    return [
        Chunk(text, document.source, document.page, sid, "", index)
        for index, text in enumerate(t for t in texts if t.strip())
    ]
