"""Tests for provider configurations."""
import pytest
from app.services.llm_providers.shared.provider_base import ProviderConfig


class TestCoreConfig:
    """Test core ProviderConfig functionality."""

    def test_settings(self):
        config = ProviderConfig(model="test-model", temperature=0.5)
        assert config.model == "test-model"
        assert config.temperature == 0.5

    def test_defaults(self):
        config = ProviderConfig()
        assert config.model == ""
        assert config.temperature == 0.7


class TestSettingsOnly:
    """Test config with only settings."""

    def test_settings(self):
        config = ProviderConfig(model="gpt-4", temperature=0.3)
        assert config.model == "gpt-4"
        assert config.temperature == 0.3


class TestConfigOnly:
    """Test provider-specific configs."""

    def test_ollama_config(self):
        config = ProviderConfig(
            base_url="http://localhost:11434",
            model="llama3.2:3b",
            extra_params={"num_ctx": 8192},
        )
        assert config.base_url == "http://localhost:11434"
        assert config.model == "llama3.2:3b"

    def test_openai_config(self):
        config = ProviderConfig(
            model="gpt-4o",
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "gpt-4o"


class TestMinimal:
    """Minimal config tests."""

    def test_basic(self):
        config = ProviderConfig(model="test")
        assert config.model == "test"


class TestNoPath:
    """Test configs without explicit paths."""

    def test_ollama_config(self):
        config = ProviderConfig(model="llama3.2:3b")
        assert config.model == "llama3.2:3b"

    def test_openai_config(self):
        config = ProviderConfig(model="gpt-4o-mini")
        assert config.model == "gpt-4o-mini"
