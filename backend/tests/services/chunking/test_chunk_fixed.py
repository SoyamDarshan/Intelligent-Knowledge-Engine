"""FixedChunker: plain character windows."""

import pytest

from app.services.chunking.base import Document
from app.services.chunking.fixed import FixedChunker


def texts(chunks):
    return [c.text for c in chunks]


class TestWindows:
    def test_2500_characters_become_1000_1000_500(self):
        chunks = FixedChunker(max_chars=1000).chunk(Document("x" * 2500, "a.txt"))

        assert [len(c.text) for c in chunks] == [1000, 1000, 500]

    def test_without_overlap_the_chunks_rebuild_the_original_text(self):
        original = "".join(str(i % 10) for i in range(2345))

        chunks = FixedChunker(max_chars=1000).chunk(Document(original, "a.txt"))

        assert "".join(texts(chunks)) == original

    def test_text_shorter_than_the_limit_is_one_chunk(self):
        chunks = FixedChunker(max_chars=1000).chunk(Document("short", "a.txt"))

        assert texts(chunks) == ["short"]

    def test_text_exactly_the_limit_is_one_chunk(self):
        chunks = FixedChunker(max_chars=10).chunk(Document("a" * 10, "a.txt"))

        assert len(chunks) == 1

    @pytest.mark.parametrize("text", ["", "   ", "\n\n"])
    def test_empty_or_blank_text_gives_no_chunks(self, text):
        assert FixedChunker(max_chars=10).chunk(Document(text, "a.txt")) == []


class TestOverlap:
    def test_neighbouring_chunks_share_the_overlap(self):
        original = "".join(chr(ord("a") + i % 26) for i in range(250))

        chunks = FixedChunker(max_chars=100, overlap_chars=20).chunk(Document(original, "a.txt"))

        for left, right in zip(chunks, chunks[1:], strict=False):
            assert left.text[-20:] == right.text[:20]
        assert all(len(c.text) <= 100 for c in chunks)

    def test_the_last_chunk_reaches_the_end_without_a_redundant_tail(self):
        original = "x" * 250

        chunks = FixedChunker(max_chars=100, overlap_chars=20).chunk(Document(original, "a.txt"))

        assert [len(c.text) for c in chunks] == [100, 100, 90]

    def test_it_terminates_with_the_smallest_possible_step(self):
        chunks = FixedChunker(max_chars=3, overlap_chars=2).chunk(Document("abcdef", "a.txt"))

        assert texts(chunks) == ["abc", "bcd", "cde", "def"]

    @pytest.mark.parametrize(("max_chars", "overlap"), [(0, 0), (10, 10), (10, 11), (10, -1)])
    def test_invalid_sizes_are_rejected(self, max_chars, overlap):
        with pytest.raises(ValueError, match="max_chars"):
            FixedChunker(max_chars=max_chars, overlap_chars=overlap)


class TestMetadata:
    def test_the_whole_page_is_one_section_numbered_in_order(self):
        chunks = FixedChunker(max_chars=10).chunk(Document("y" * 25, "report.md", page=3))

        assert {c.section_id for c in chunks} == {"report.md:p3:s0"}
        assert [c.chunk_index for c in chunks] == [0, 1, 2]
        assert {(c.source, c.page, c.heading) for c in chunks} == {("report.md", 3, "")}

    def test_ids_are_the_same_every_time(self):
        document = Document("z" * 100, "a.txt")

        assert FixedChunker(max_chars=30).chunk(document) == FixedChunker(max_chars=30).chunk(
            document
        )

    def test_non_ascii_text_is_cut_by_characters_not_bytes(self):
        chunks = FixedChunker(max_chars=2).chunk(Document("éàüñ", "a.txt"))

        assert texts(chunks) == ["éà", "üñ"]
