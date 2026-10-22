"""SectionChunker: Markdown sections, sentence packing, atomic blocks."""

import pytest

from app.services.chunking.base import Document
from app.services.chunking.section import SectionChunker


def chunks_of(text, max_chars=1000, source="doc.md", page=0):
    return SectionChunker(max_chars=max_chars).chunk(Document(text, source, page))


def view(chunks):
    return [(c.section_id, c.heading, c.chunk_index, c.text) for c in chunks]


class TestSections:
    def test_two_headings_give_two_sections_with_their_headings(self):
        chunks = chunks_of("# One\n\nfirst body.\n\n# Two\n\nsecond body.")

        assert view(chunks) == [
            ("doc.md:p0:s1", "One", 0, "first body."),
            ("doc.md:p0:s2", "Two", 0, "second body."),
        ]

    def test_chunk_index_restarts_in_each_section(self):
        text = "# A\n\n" + "Alpha one. Alpha two. Alpha three.\n\n# B\n\nBeta one. Beta two."

        chunks = chunks_of(text, max_chars=12)

        indexes = {}
        for c in chunks:
            indexes.setdefault(c.section_id, []).append(c.chunk_index)
        assert all(v == list(range(len(v))) for v in indexes.values())
        assert len(indexes) == 2

    def test_nested_headings_form_a_path(self):
        text = "# A\n\n## B\n\nb text.\n\n### C\n\nc text.\n\n## D\n\nd text.\n\n# E\n\ne text."

        headings = [c.heading for c in chunks_of(text)]

        assert headings == ["A > B", "A > B > C", "A > D", "E"]

    def test_a_skipped_level_still_nests_under_the_parent(self):
        assert [c.heading for c in chunks_of("# A\n\n### C\n\nbody.")] == ["A > C"]

    def test_text_before_the_first_heading_is_section_zero(self):
        chunks = chunks_of("Preface text.\n\n# Title\n\nBody.")

        assert [(c.section_id, c.heading) for c in chunks] == [
            ("doc.md:p0:s0", ""),
            ("doc.md:p0:s1", "Title"),
        ]

    def test_text_without_headings_is_one_section(self):
        chunks = chunks_of("Just text. Nothing else.")

        assert view(chunks) == [("doc.md:p0:s0", "", 0, "Just text. Nothing else.")]

    def test_a_heading_with_no_body_gives_no_chunk_but_keeps_later_ids_stable(self):
        chunks = chunks_of("# A\n\n# B\n\nbody of b.")

        assert view(chunks) == [("doc.md:p0:s2", "B", 0, "body of b.")]

    @pytest.mark.parametrize("text", ["", "   ", "\n\n\n", "# Only a heading"])
    def test_documents_with_no_body_text_give_no_chunks(self, text):
        assert chunks_of(text) == []

    def test_source_and_page_are_carried_into_every_chunk(self):
        chunks = chunks_of("# A\n\nbody.", source="manual.md", page=4)

        assert [(c.source, c.page, c.section_id) for c in chunks] == [
            ("manual.md", 4, "manual.md:p4:s1")
        ]


class TestHeadingRecognition:
    @pytest.mark.parametrize("fence", ["```", "~~~"])
    def test_a_heading_inside_a_code_fence_is_not_a_heading(self, fence):
        text = f"# Real\n\n{fence}\n# not a heading\n{fence}\n\nafter."

        chunks = chunks_of(text)

        assert {c.heading for c in chunks} == {"Real"}
        assert any("# not a heading" in c.text for c in chunks)

    def test_an_unclosed_fence_keeps_the_rest_as_code_without_crashing(self):
        chunks = chunks_of("# A\n\n```\n# inside\nmore")

        assert [c.heading for c in chunks] == ["A"]
        assert "# inside" in chunks[0].text

    def test_closing_hashes_are_not_part_of_the_title(self):
        assert [c.heading for c in chunks_of("## Title ##\n\nbody.")] == ["Title"]

    @pytest.mark.parametrize(
        "line", ["#NoSpace", "####### seven", "    # indented code", "text # x"]
    )
    def test_lines_that_are_not_headings_stay_in_the_text(self, line):
        chunks = chunks_of(f"{line}\n\nbody.")

        assert {c.heading for c in chunks} == {""}

    def test_non_ascii_headings_and_text_work(self):
        chunks = chunks_of("# Über uns\n\nCafé ouvert. Éric arrive.", max_chars=14)

        assert chunks[0].heading == "Über uns"
        assert [c.text for c in chunks] == ["Café ouvert.", "Éric arrive."]


class TestLineEndings:
    def test_crlf_and_cr_give_the_same_chunks_as_lf(self):
        lf = "# A\n\nOne. Two.\n\n## B\n\nThree."

        assert chunks_of(lf.replace("\n", "\r\n")) == chunks_of(lf)
        assert chunks_of(lf.replace("\n", "\r")) == chunks_of(lf)

    def test_the_same_input_always_gives_the_same_chunks(self):
        text = "# A\n\nOne. Two. Three.\n\n## B\n\nFour."

        assert chunks_of(text, max_chars=10) == chunks_of(text, max_chars=10)


class TestPacking:
    def test_a_section_that_fits_is_one_chunk_with_paragraphs_kept(self):
        chunks = chunks_of("# A\n\nFirst paragraph.\n\nSecond paragraph.")

        assert [c.text for c in chunks] == ["First paragraph.\n\nSecond paragraph."]

    @pytest.mark.parametrize("limit", [30, 60, 100, 500])
    def test_chunks_hold_whole_sentences_within_the_limit(self, limit):
        sentences = [f"Sentence number {n} is here." for n in range(12)]

        chunks = chunks_of(" ".join(sentences), max_chars=limit)

        assert all(len(c.text) <= limit for c in chunks)
        assert all(c.text.endswith(".") for c in chunks)
        assert " ".join(c.text for c in chunks) == " ".join(sentences)

    def test_a_single_sentence_over_the_limit_is_cut_into_limit_sized_pieces(self):
        long_sentence = "x" * 150

        chunks = chunks_of(long_sentence, max_chars=50)

        assert [len(c.text) for c in chunks] == [50, 50, 50]
        assert "".join(c.text for c in chunks) == long_sentence

    def test_a_code_block_longer_than_the_limit_stays_whole_and_alone(self):
        code = "```\n" + "\n".join(f"line {i}" for i in range(20)) + "\n```"

        chunks = chunks_of(f"Before it.\n\n{code}\n\nAfter it.", max_chars=40)

        assert [c.text for c in chunks] == ["Before it.", code, "After it."]
        assert len(chunks[1].text) > 40

    def test_a_table_is_never_split(self):
        table = "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |"

        chunks = chunks_of(f"Intro text.\n\n{table}", max_chars=20)

        assert table in [c.text for c in chunks]

    def test_list_items_keep_their_line_breaks_when_packed_together(self):
        chunks = chunks_of("- first item\n- second item\n- third item", max_chars=100)

        assert [c.text for c in chunks] == ["- first item\n- second item\n- third item"]

    def test_list_items_split_between_chunks_when_they_do_not_fit(self):
        chunks = chunks_of("- first item\n- second item\n- third item", max_chars=26)

        assert [c.text for c in chunks] == ["- first item\n- second item", "- third item"]

    def test_overlap_is_accepted_and_has_no_effect(self):
        text = "One sentence. Another sentence. A third sentence."

        with_overlap = SectionChunker(max_chars=30, overlap_chars=20).chunk(Document(text, "d"))
        without = SectionChunker(max_chars=30, overlap_chars=0).chunk(Document(text, "d"))

        assert with_overlap == without

    @pytest.mark.parametrize(("size", "overlap"), [(0, 0), (10, 10), (10, -1)])
    def test_invalid_sizes_are_rejected(self, size, overlap):
        with pytest.raises(ValueError, match="max_chars"):
            SectionChunker(max_chars=size, overlap_chars=overlap)
