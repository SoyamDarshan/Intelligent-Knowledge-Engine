"""Markdown helpers used by section-aware chunking."""

import pytest

from app.services.chunking.markdown import split_blocks, split_sentences


def sentences(text):
    return [sentence for _, sentence in split_sentences(text)]


class TestSentences:
    def test_splits_after_terminators_followed_by_a_capital(self):
        assert sentences("It works. Does it? Yes! Good.") == [
            "It works.",
            "Does it?",
            "Yes!",
            "Good.",
        ]

    def test_a_lower_case_follow_on_is_not_a_boundary(self):
        assert sentences("Use tools, e.g. the CLI. Then stop.") == [
            "Use tools, e.g. the CLI.",
            "Then stop.",
        ]

    def test_a_number_without_a_following_space_is_not_a_boundary(self):
        assert sentences("Pi is 3.14 roughly. Next.") == ["Pi is 3.14 roughly.", "Next."]

    def test_digits_quotes_and_brackets_can_start_a_sentence(self):
        assert sentences('Done. 2 more. "Quote" ends. (Aside) too.') == [
            "Done.",
            "2 more.",
            '"Quote" ends.',
            "(Aside) too.",
        ]

    def test_known_limit_a_title_before_a_name_splits(self):
        assert sentences("Ask Dr. Smith today.") == ["Ask Dr.", "Smith today."]

    def test_the_gap_before_each_sentence_is_kept(self):
        assert split_sentences("One.  Two.\nThree.") == [
            ("", "One."),
            ("  ", "Two."),
            ("\n", "Three."),
        ]

    def test_every_list_item_starts_a_new_piece(self):
        assert sentences("Intro\n- one\n- two\n1. three") == ["Intro", "- one", "- two", "1. three"]

    def test_empty_text_has_no_sentences(self):
        assert split_sentences("") == []


class TestBlocks:
    def test_paragraphs_are_separated_by_blank_lines(self):
        blocks = split_blocks(["one", "two", "", "", "three"])

        assert [(b.text, b.atomic) for b in blocks] == [("one\ntwo", False), ("three", False)]

    def test_fences_and_tables_are_atomic(self):
        lines = ["intro", "```py", "x = 1", "", "y = 2", "```", "| a |", "|---|", "after"]

        blocks = split_blocks(lines)

        assert [(b.text, b.atomic) for b in blocks] == [
            ("intro", False),
            ("```py\nx = 1\n\ny = 2\n```", True),
            ("| a |\n|---|", True),
            ("after", False),
        ]

    def test_a_blank_line_inside_a_fence_does_not_end_it(self):
        blocks = split_blocks(["```", "a", "", "b", "```"])

        assert len(blocks) == 1 and blocks[0].atomic

    @pytest.mark.parametrize("lines", [[], [""], ["", "  ", ""]])
    def test_blank_input_has_no_blocks(self, lines):
        assert split_blocks(lines) == []
