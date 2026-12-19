"""Fixed-size character windows: the simplest strategy, used as a baseline."""

from app.services.chunking.base import Chunk, Document, check_sizes, unstructured_chunks


class FixedChunker:
    """Cuts the text every ``max_chars`` characters, repeating ``overlap_chars`` at each cut.

    It ignores words, sentences and structure, so chunks can start and end mid-word.
    """

    def __init__(self, max_chars: int, overlap_chars: int = 0) -> None:
        check_sizes(max_chars, overlap_chars)
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars

    def chunk(self, document: Document) -> list[Chunk]:
        text = document.text
        step = self.max_chars - self.overlap_chars
        pieces = []
        start = 0
        while start < len(text):
            end = min(start + self.max_chars, len(text))
            pieces.append(text[start:end])
            if end == len(text):
                break
            start += step
        return unstructured_chunks(document, pieces)
