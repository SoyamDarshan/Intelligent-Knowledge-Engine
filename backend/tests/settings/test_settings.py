"""Tests for the settings package: defaults, env names, validation and .env handling."""

import dataclasses  # noqa: I001 baseline
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.settings import Settings, settings
from app.core.settings.books import BooksSettings
from app.core.settings.llm import LLMSettings

ENV_NAMES = [
    "PROJECT_NAME",
    "REDIS_URL",
    "DEFAULT_MODEL",
    "OLLAMA_BASE_URL",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "BOOKS_QDRANT_URL",
    "BOOKS_OLLAMA_URL",
    "BOOKS_COLLECTION",
    "BOOKS_DATA_DIR",
    "BOOKS_PIECE_CHARS",
    "BOOKS_MIN_SIMILARITY",
]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """No inherited variables and no .env in the working directory."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


class TestDefaults:
    def test_defaults(self):
        s = Settings()

        assert s.app.project_name == "RAG Agent Interface"
        assert s.app.redis_url == "redis://redis:6379/0"
        assert s.llm.default_model == "qwen3.5:9b"
        assert s.llm.ollama_base_url == "http://localhost:11434"
        assert (s.llm.openai_api_key, s.llm.anthropic_api_key, s.llm.gemini_api_key) == ("", "", "")

    def test_book_store_defaults(self):
        b = Settings().books

        assert (b.qdrant_url, b.ollama_url) == ("http://localhost:6333", "http://localhost:11434")
        assert (b.collection, b.embedding_model, b.embedding_dimension) == (
            "books",
            "embeddinggemma",
            768,
        )
        assert b.data_dir == Path.home() / ".ike"

    def test_module_level_settings_is_a_settings_instance(self):
        assert isinstance(settings, Settings)


class TestEnvironmentNames:
    @pytest.mark.parametrize(
        ("env_name", "value", "group", "attribute", "expected"),
        [
            ("PROJECT_NAME", "IKE", "app", "project_name", "IKE"),
            ("REDIS_URL", "redis://r:1/2", "app", "redis_url", "redis://r:1/2"),
            ("DEFAULT_MODEL", "mistral", "llm", "default_model", "mistral"),
            ("OLLAMA_BASE_URL", "http://h:1", "llm", "ollama_base_url", "http://h:1"),
            ("OPENAI_API_KEY", "k1", "llm", "openai_api_key", "k1"),
            ("ANTHROPIC_API_KEY", "k2", "llm", "anthropic_api_key", "k2"),
            ("GEMINI_API_KEY", "k3", "llm", "gemini_api_key", "k3"),
            ("OPENROUTER_API_KEY", "k4", "llm", "openrouter_api_key", "k4"),
            ("BOOKS_QDRANT_URL", "http://q:1", "books", "qdrant_url", "http://q:1"),
            ("BOOKS_OLLAMA_URL", "http://o:2", "books", "ollama_url", "http://o:2"),
            ("BOOKS_COLLECTION", "trial", "books", "collection", "trial"),
            ("BOOKS_DATA_DIR", "store", "books", "data_dir", Path("store")),
            ("BOOKS_PIECE_CHARS", "500", "books", "piece_chars", 500),
        ],
    )
    def test_each_variable_overrides_its_field(  # noqa: PLR0913 baseline
        self, monkeypatch, env_name, value, group, attribute, expected
    ):
        monkeypatch.setenv(env_name, value)

        assert getattr(getattr(Settings(), group), attribute) == expected

    def test_variable_names_are_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("default_model", "lower")

        assert Settings().llm.default_model == "lower"


class TestValidation:
    def test_piece_size_has_a_floor(self, monkeypatch):
        monkeypatch.setenv("BOOKS_PIECE_CHARS", "10")

        with pytest.raises(ValidationError):
            BooksSettings()

    @pytest.mark.parametrize("value", ["-0.1", "1.5"])
    def test_min_similarity_must_be_between_zero_and_one(self, monkeypatch, value):
        monkeypatch.setenv("BOOKS_MIN_SIMILARITY", value)

        with pytest.raises(ValidationError):
            BooksSettings()


class TestDotEnvFile:
    def test_values_are_read_from_dot_env_in_the_working_directory(self, tmp_path):
        (tmp_path / ".env").write_text("DEFAULT_MODEL=from-file\nBOOKS_COLLECTION=trial\n")

        s = Settings()

        assert s.llm.default_model == "from-file"
        assert s.books.collection == "trial"

    def test_real_environment_wins_over_dot_env(self, monkeypatch, tmp_path):
        (tmp_path / ".env").write_text("DEFAULT_MODEL=from-file\n")
        monkeypatch.setenv("DEFAULT_MODEL", "from-env")

        assert Settings().llm.default_model == "from-env"

    def test_unrelated_keys_in_dot_env_are_ignored(self, tmp_path):
        (tmp_path / ".env").write_text("SOMETHING_ELSE=1\nBOOKS_PIECE_CHARS=600\n")

        assert Settings().books.piece_chars == 600


class TestAggregate:
    def test_settings_object_is_read_only(self):
        with pytest.raises(dataclasses.FrozenInstanceError):
            Settings().llm = LLMSettings()  # type: ignore[misc]

    def test_a_new_instance_sees_the_current_environment(self, monkeypatch):
        before = Settings().llm.default_model
        monkeypatch.setenv("DEFAULT_MODEL", "changed")

        assert before == "qwen3.5:9b"
        assert Settings().llm.default_model == "changed"
