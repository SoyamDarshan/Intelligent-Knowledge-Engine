"""Tests for the settings package: defaults, env names, validation and .env handling."""

import dataclasses

import pytest
from pydantic import ValidationError

from app.core.settings import Settings, settings
from app.core.settings.chunking import STRATEGY_NAMES, ChunkingSettings
from app.core.settings.retrieval import RetrievalSettings
from app.core.settings.vector_store import VectorStoreSettings

ENV_NAMES = [
    "PROJECT_NAME",
    "REDIS_URL",
    "QDRANT_HOST",
    "QDRANT_PORT",
    "QDRANT_COLLECTION",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSION",
    "CHUNKING_STRATEGY",
    "CHUNKING_MAX_CHARS",
    "CHUNKING_OVERLAP_CHARS",
    "RETRIEVAL_LIMIT",
    "RETRIEVAL_SCORE_THRESHOLD",
    "RETRIEVAL_EXPAND_SECTION",
    "DEFAULT_MODEL",
    "OLLAMA_BASE_URL",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """No inherited variables and no .env in the working directory."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


class TestDefaults:
    def test_legacy_defaults_are_unchanged(self):
        s = Settings()

        assert s.app.project_name == "RAG Agent Interface"
        assert s.app.redis_url == "redis://redis:6379/0"
        assert (s.vector_store.host, s.vector_store.port) == ("qdrant", 6333)
        assert s.vector_store.collection == "documents"
        assert s.llm.default_model == "llama3.2:3b"
        assert s.llm.ollama_base_url == "http://ollama:11434"
        assert (s.llm.openai_api_key, s.llm.anthropic_api_key, s.llm.gemini_api_key) == ("", "", "")

    def test_values_that_were_hard_coded_are_now_settings_with_the_same_defaults(self):
        s = Settings()

        assert s.embeddings.model == "nomic-embed-text"
        assert s.embeddings.dimension == 768
        assert s.retrieval.limit == 5
        assert s.retrieval.score_threshold == 0.5
        assert s.retrieval.expand_section is False

    def test_chunking_defaults_match_the_upload_splitter(self):
        c = Settings().chunking

        assert (c.strategy, c.max_chars, c.overlap_chars) == ("recursive", 4000, 200)

    def test_module_level_settings_is_a_settings_instance(self):
        assert isinstance(settings, Settings)


class TestEnvironmentNames:
    @pytest.mark.parametrize(
        ("env_name", "value", "group", "attribute", "expected"),
        [
            ("PROJECT_NAME", "IKE", "app", "project_name", "IKE"),
            ("REDIS_URL", "redis://r:1/2", "app", "redis_url", "redis://r:1/2"),
            ("QDRANT_HOST", "db", "vector_store", "host", "db"),
            ("QDRANT_PORT", "7000", "vector_store", "port", 7000),
            ("QDRANT_COLLECTION", "kb", "vector_store", "collection", "kb"),
            ("DEFAULT_MODEL", "mistral", "llm", "default_model", "mistral"),
            ("OLLAMA_BASE_URL", "http://h:1", "llm", "ollama_base_url", "http://h:1"),
            ("OPENAI_API_KEY", "k1", "llm", "openai_api_key", "k1"),
            ("ANTHROPIC_API_KEY", "k2", "llm", "anthropic_api_key", "k2"),
            ("GEMINI_API_KEY", "k3", "llm", "gemini_api_key", "k3"),
            ("EMBEDDING_MODEL", "other", "embeddings", "model", "other"),
            ("EMBEDDING_DIMENSION", "384", "embeddings", "dimension", 384),
            ("CHUNKING_STRATEGY", "section", "chunking", "strategy", "section"),
            ("CHUNKING_MAX_CHARS", "500", "chunking", "max_chars", 500),
            ("CHUNKING_OVERLAP_CHARS", "50", "chunking", "overlap_chars", 50),
            ("RETRIEVAL_LIMIT", "9", "retrieval", "limit", 9),
            ("RETRIEVAL_SCORE_THRESHOLD", "0.8", "retrieval", "score_threshold", 0.8),
            ("RETRIEVAL_EXPAND_SECTION", "true", "retrieval", "expand_section", True),
        ],
    )
    def test_each_variable_overrides_its_field(
        self, monkeypatch, env_name, value, group, attribute, expected
    ):
        monkeypatch.setenv(env_name, value)

        assert getattr(getattr(Settings(), group), attribute) == expected

    def test_variable_names_are_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("qdrant_host", "lower")

        assert Settings().vector_store.host == "lower"


class TestChunkingValidation:
    def test_unknown_strategy_is_rejected(self, monkeypatch):
        monkeypatch.setenv("CHUNKING_STRATEGY", "semantic")

        with pytest.raises(ValidationError):
            ChunkingSettings()

    def test_strategy_names_list_matches_the_allowed_values(self):
        assert STRATEGY_NAMES == ("recursive", "fixed", "section")

    @pytest.mark.parametrize("value", ["0", "-5"])
    def test_max_chars_must_be_positive(self, monkeypatch, value):
        monkeypatch.setenv("CHUNKING_MAX_CHARS", value)

        with pytest.raises(ValidationError):
            ChunkingSettings()

    @pytest.mark.parametrize("overlap", ["1000", "1500"])
    def test_overlap_must_be_smaller_than_max(self, monkeypatch, overlap):
        monkeypatch.setenv("CHUNKING_MAX_CHARS", "1000")
        monkeypatch.setenv("CHUNKING_OVERLAP_CHARS", overlap)

        with pytest.raises(ValidationError, match="overlap_chars"):
            ChunkingSettings()

    def test_negative_overlap_is_rejected(self, monkeypatch):
        monkeypatch.setenv("CHUNKING_OVERLAP_CHARS", "-1")

        with pytest.raises(ValidationError):
            ChunkingSettings()

    def test_lowering_max_alone_conflicts_with_the_default_overlap(self, monkeypatch):
        monkeypatch.setenv("CHUNKING_MAX_CHARS", "100")

        with pytest.raises(ValidationError, match="CHUNKING_OVERLAP_CHARS"):
            ChunkingSettings()

    def test_a_consistent_pair_is_accepted(self, monkeypatch):
        monkeypatch.setenv("CHUNKING_MAX_CHARS", "100")
        monkeypatch.setenv("CHUNKING_OVERLAP_CHARS", "10")

        c = ChunkingSettings()

        assert (c.max_chars, c.overlap_chars) == (100, 10)


class TestOtherValidation:
    def test_retrieval_limit_must_be_positive(self, monkeypatch):
        monkeypatch.setenv("RETRIEVAL_LIMIT", "0")

        with pytest.raises(ValidationError):
            RetrievalSettings()

    @pytest.mark.parametrize("value", ["-0.1", "1.5"])
    def test_score_threshold_must_be_between_zero_and_one(self, monkeypatch, value):
        monkeypatch.setenv("RETRIEVAL_SCORE_THRESHOLD", value)

        with pytest.raises(ValidationError):
            RetrievalSettings()

    @pytest.mark.parametrize("value", ["0", "1"])
    def test_score_threshold_bounds_are_inclusive(self, monkeypatch, value):
        monkeypatch.setenv("RETRIEVAL_SCORE_THRESHOLD", value)

        assert RetrievalSettings().score_threshold == float(value)

    @pytest.mark.parametrize("value", ["abc", "0", "70000"])
    def test_qdrant_port_must_be_a_valid_port(self, monkeypatch, value):
        monkeypatch.setenv("QDRANT_PORT", value)

        with pytest.raises(ValidationError):
            VectorStoreSettings()

    def test_embedding_dimension_must_be_positive(self, monkeypatch):
        monkeypatch.setenv("EMBEDDING_DIMENSION", "0")

        with pytest.raises(ValidationError):
            Settings()


class TestDotEnvFile:
    def test_values_are_read_from_dot_env_in_the_working_directory(self, tmp_path):
        (tmp_path / ".env").write_text("QDRANT_HOST=from-file\nCHUNKING_STRATEGY=fixed\n")

        s = Settings()

        assert s.vector_store.host == "from-file"
        assert s.chunking.strategy == "fixed"

    def test_real_environment_wins_over_dot_env(self, monkeypatch, tmp_path):
        (tmp_path / ".env").write_text("QDRANT_HOST=from-file\n")
        monkeypatch.setenv("QDRANT_HOST", "from-env")

        assert Settings().vector_store.host == "from-env"

    def test_unrelated_keys_in_dot_env_are_ignored(self, tmp_path):
        (tmp_path / ".env").write_text("SOMETHING_ELSE=1\nQDRANT_PORT=6400\n")

        assert Settings().vector_store.port == 6400


class TestAggregate:
    def test_settings_object_is_read_only(self):
        with pytest.raises(dataclasses.FrozenInstanceError):
            Settings().vector_store = VectorStoreSettings()  # type: ignore[misc]

    def test_a_new_instance_sees_the_current_environment(self, monkeypatch):
        before = Settings().vector_store.host
        monkeypatch.setenv("QDRANT_HOST", "changed")

        assert before == "qdrant"
        assert Settings().vector_store.host == "changed"
