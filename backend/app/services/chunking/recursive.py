"""LangChain's recursive splitter: today's upload behaviour, and the default strategy."""

from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.services.chunking.base import Chunk, Document, check_sizes, unstructured_chunks


class RecursiveChunker:
    """Splits on paragraph, line, word and character boundaries, in that order of preference.

    The only strategy that imports LangChain; it keeps the chunks identical to what the
    upload endpoint produced before chunking became configurable.
    """

    def __init__(self, max_chars: int, overlap_chars: int = 0) -> None:
        check_sizes(max_chars, overlap_chars)
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_chars, chunk_overlap=overlap_chars
        )

    def chunk(self, document: Document) -> list[Chunk]:
        return unstructured_chunks(document, self._splitter.split_text(document.text))
