"""Section-aware chunking for Markdown: split at headings, pack whole sentences."""

from collections.abc import Iterator

from app.services.chunking.base import Chunk, Document, check_sizes, section_id
from app.services.chunking.markdown import Block, split_blocks, split_sections, split_sentences

PARAGRAPH_BREAK = "\n\n"


class SectionChunker:
    """Keeps each section's text together and breaks only at sentence boundaries.

    A chunk holds whole sentences up to ``max_chars``. Code fences and tables are never split,
    so a chunk holding one can be longer than ``max_chars``. A single sentence longer than
    ``max_chars`` is cut into ``max_chars`` pieces. ``overlap_chars`` is accepted so every
    strategy takes the same arguments, but is not used: chunks break at sentence boundaries.
    """

    def __init__(self, max_chars: int, overlap_chars: int = 0) -> None:
        check_sizes(max_chars, overlap_chars)
        self.max_chars = max_chars

    def chunk(self, document: Document) -> list[Chunk]:
        chunks: list[Chunk] = []
        for section in split_sections(document.text):
            sid = section_id(document, section.ordinal)
            texts = self._pack(split_blocks(section.lines))
            for index, text in enumerate(texts):
                chunks.append(
                    Chunk(text, document.source, document.page, sid, section.heading, index)
                )
        return chunks

    def _pack(self, blocks: list[Block]) -> list[str]:
        packed: list[str] = []
        current = ""
        for joiner, text in self._units(blocks):
            if not current:
                current = text
            elif len(current) + len(joiner) + len(text) <= self.max_chars:
                current += joiner + text
            else:
                packed.append(current)
                current = text
        if current:
            packed.append(current)
        return packed

    def _units(self, blocks: list[Block]) -> Iterator[tuple[str, str]]:
        """Yield ``(joiner, text)``: the pieces to pack and what precedes each in a chunk."""
        for block in blocks:
            if block.atomic:
                yield PARAGRAPH_BREAK, block.text
                continue
            for number, (gap, sentence) in enumerate(split_sentences(block.text)):
                joiner = PARAGRAPH_BREAK if number == 0 else gap
                for part, piece in enumerate(self._cut(sentence)):
                    yield (joiner if part == 0 else ""), piece

    def _cut(self, sentence: str) -> list[str]:
        size = self.max_chars
        return [sentence[i : i + size] for i in range(0, len(sentence), size)]
