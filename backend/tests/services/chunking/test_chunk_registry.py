"""The registry maps the CHUNKING_STRATEGY setting to a chunker."""

import re

import pytest

from app.core.settings.chunking import STRATEGY_NAMES, ChunkingSettings
from app.services.chunking import Chunk, ChunkingError, Document, get_chunker, strategy_names
from app.services.chunking.fixed import FixedChunker
from app.services.chunking.recursive import RecursiveChunker
from app.services.chunking.section import SectionChunker

SAMPLE = Document(
    "# Guide\n\nFirst paragraph here. It has two sentences.\n\n## Install\n\n"
    "Run the installer. Then restart the shell. " * 6,
    "guide.md",
    page=2,
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    for name in ("CHUNKING_STRATEGY", "CHUNKING_MAX_CHARS", "CHUNKING_OVERLAP_CHARS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


class TestSelection:
    def test_registry_names_equal_the_names_the_settings_allow(self):
        assert strategy_names() == STRATEGY_NAMES

    @pytest.mark.parametrize(
        ("name", "expected"),
        [("recursive", RecursiveChunker), ("fixed", FixedChunker), ("section", SectionChunker)],
    )
    def test_each_name_builds_its_strategy(self, name, expected):
        config = ChunkingSettings(strategy=name, max_chars=500, overlap_chars=50)

        assert isinstance(get_chunker(config), expected)

    def test_the_default_setting_is_the_recursive_strategy(self):
        assert isinstance(get_chunker(ChunkingSettings()), RecursiveChunker)

    def test_the_environment_variable_selects_the_strategy(self, monkeypatch):
        monkeypatch.setenv("CHUNKING_STRATEGY", "section")

        assert isinstance(get_chunker(ChunkingSettings()), SectionChunker)

    def test_an_unknown_name_names_the_valid_ones(self):
        bypassing_validation = ChunkingSettings.model_construct(
            strategy="semantic", max_chars=100, overlap_chars=0
        )

        with pytest.raises(ChunkingError, match="recursive, fixed, section"):
            get_chunker(bypassing_validation)

    def test_size_settings_reach_the_chunker(self):
        config = ChunkingSettings(strategy="fixed", max_chars=7, overlap_chars=2)

        chunker = get_chunker(config)

        assert (chunker.max_chars, chunker.overlap_chars) == (7, 2)


@pytest.mark.parametrize("name", STRATEGY_NAMES)
class TestEveryStrategyKeepsTheContract:
    def build(self, name):
        return get_chunker(ChunkingSettings(strategy=name, max_chars=120, overlap_chars=10))

    def test_chunks_carry_source_page_and_a_well_formed_section_id(self, name):
        chunks = self.build(name).chunk(SAMPLE)

        assert chunks and all(isinstance(c, Chunk) for c in chunks)
        assert {(c.source, c.page) for c in chunks} == {("guide.md", 2)}
        assert all(re.fullmatch(r"guide\.md:p2:s\d+", c.section_id) for c in chunks)

    def test_chunk_indexes_count_up_from_zero_within_each_section(self, name):
        chunks = self.build(name).chunk(SAMPLE)

        by_section = {}
        for c in chunks:
            by_section.setdefault(c.section_id, []).append(c.chunk_index)
        assert all(indexes == list(range(len(indexes))) for indexes in by_section.values())

    def test_no_chunk_is_empty_and_none_is_blank(self, name):
        assert all(c.text.strip() for c in self.build(name).chunk(SAMPLE))

    def test_empty_text_gives_no_chunks(self, name):
        assert self.build(name).chunk(Document("", "x.md")) == []

    def test_the_same_input_gives_the_same_chunks(self, name):
        chunker = self.build(name)

        assert chunker.chunk(SAMPLE) == chunker.chunk(SAMPLE)
