"""RecursiveChunker: must match the splitter the upload path used before."""

import pytest
from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.services.chunking.base import Document
from app.services.chunking.recursive import RecursiveChunker

LONG_TEXT = "alpha beta gamma delta epsilon. " * 300  # 9,600 characters


class TestSameAsLangChain:
    def test_chunks_equal_the_default_langchain_splitter_output(self):
        expected = RecursiveCharacterTextSplitter().split_text(LONG_TEXT)

        chunks = RecursiveChunker(max_chars=4000, overlap_chars=200).chunk(
            Document(LONG_TEXT, "long.txt")
        )

        assert [c.text for c in chunks] == expected

    def test_long_text_gives_three_chunks_none_over_the_limit(self):
        chunks = RecursiveChunker(max_chars=4000, overlap_chars=200).chunk(
            Document(LONG_TEXT, "long.txt")
        )

        assert len(chunks) == 3
        assert all(len(c.text) <= 4000 for c in chunks)

    def test_smaller_limits_are_respected(self):
        chunks = RecursiveChunker(max_chars=500, overlap_chars=50).chunk(
            Document(LONG_TEXT, "long.txt")
        )

        assert len(chunks) > 3
        assert all(len(c.text) <= 500 for c in chunks)


class TestEdges:
    def test_text_under_the_limit_is_one_chunk(self):
        chunks = RecursiveChunker(max_chars=4000, overlap_chars=200).chunk(
            Document("short note", "n.txt")
        )

        assert [c.text for c in chunks] == ["short note"]

    @pytest.mark.parametrize("text", ["", "  \n "])
    def test_empty_or_blank_text_gives_no_chunks(self, text):
        assert RecursiveChunker(max_chars=100).chunk(Document(text, "n.txt")) == []

    def test_overlap_not_smaller_than_the_limit_is_rejected(self):
        with pytest.raises(ValueError, match="max_chars"):
            RecursiveChunker(max_chars=100, overlap_chars=100)

    def test_the_whole_page_is_one_section_numbered_in_order(self):
        chunks = RecursiveChunker(max_chars=500, overlap_chars=0).chunk(
            Document(LONG_TEXT, "long.txt", page=2)
        )

        assert {c.section_id for c in chunks} == {"long.txt:p2:s0"}
        assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
        assert {(c.source, c.page, c.heading) for c in chunks} == {("long.txt", 2, "")}
