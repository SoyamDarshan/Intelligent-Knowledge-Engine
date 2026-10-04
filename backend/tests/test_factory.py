"""Tests for provider factory and catalog."""
import pytest
import os
from unittest.mock import patch
from app.services.llm_providers.shared.factory import (
    get_llm_provider,
    list_provider_catalog,
    register_provider,
    get_provider_class,
    SUPPORTED_PROVIDERS,
    REQUIRED_API_KEYS,
)
from app.services.llm_providers.shared.provider_base import LLMProvider, ProviderConfig
from app.services.llm_providers.shared.capabilities import PROVIDER_CAPABILITIES_CATALOG


class MockProvider(LLMProvider):
    """Mock provider for testing."""

    def __init__(self, config: ProviderConfig = None):
        super().__init__(config or ProviderConfig(model="test"))

    def get_capabilities(self):
        from app.services.llm_providers.shared.capabilities import ProviderCapabilities, ModelType
        return ProviderCapabilities(
            provider_id="mock",
            display_name="Mock Provider",
            supported_models=[ModelType.CHAT],
            supports_streaming=True,
            supports_embeddings=False,
            supports_function_calling=False,
            supports_vision=False,
            max_context_window=4096,
            default_model="test",
        )

    async def chat_stream(self, prompt: str, history: list):
        yield "mock response"


class TestProviderCatalog:
    """Test provider catalog structure."""

    def test_catalog_structure(self):
        catalog = list_provider_catalog()
        assert "default_provider" in catalog
        assert "default_model" in catalog
        assert "providers" in catalog
        assert isinstance(catalog["providers"], list)

    def test_catalog_providers_list(self):
        catalog = list_provider_catalog()
        provider_ids = [p["id"] for p in catalog["providers"]]
        assert "ollama" in provider_ids
        assert "openai" in provider_ids
        assert "anthropic" in provider_ids
        assert "gemini" in provider_ids

    def test_ollama_always_available(self):
        catalog = list_provider_catalog()
        ollama = next(p for p in catalog["providers"] if p["id"] == "ollama")
        assert ollama["available"] is True

    def test_cloud_providers_require_api_key(self):
        catalog = list_provider_catalog()
        for provider in catalog["providers"]:
            if provider["id"] in ["openai", "anthropic", "gemini"]:
                assert provider["requires_api_key"] is True
            else:
                assert provider["requires_api_key"] is False

    def test_all_providers_have_models(self):
        catalog = list_provider_catalog()
        for provider in catalog["providers"]:
            assert "models" in provider
            assert isinstance(provider["models"], list)
            assert len(provider["models"]) > 0

    def test_all_providers_have_capabilities(self):
        catalog = list_provider_catalog()
        for provider in catalog["providers"]:
            assert "capabilities" in provider
            assert isinstance(provider["capabilities"], dict)

    def test_default_model_is_ollama_default(self):
        catalog = list_provider_catalog()
        assert catalog["default_model"] == "llama3.2:3b"

    def test_default_provider_is_ollama(self):
        catalog = list_provider_catalog()
        assert catalog["default_provider"] == "ollama"


class TestGetLLMProvider:
    """Test get_llm_provider factory function."""

    def test_get_ollama_provider(self, temp_env_vars):
        provider = get_llm_provider("ollama")
        assert provider is not None
        assert provider.config.model == "llama3.2:3b"

    def test_get_ollama_provider_default_model(self, temp_env_vars):
        provider = get_llm_provider("ollama", "mistral:7b")
        assert provider.config.model == "mistral:7b"

    def test_get_openai_provider(self, temp_env_vars):
        provider = get_llm_provider("openai")
        assert provider is not None

    def test_get_anthropic_provider(self, temp_env_vars):
        provider = get_llm_provider("anthropic")
        assert provider is not None

    def test_get_gemini_provider(self, temp_env_vars):
        provider = get_llm_provider("gemini")
        assert provider is not None

    def test_get_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            get_llm_provider("unknown")

    def test_openai_requires_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="OPENAI_API_KEY is not configured"):
                get_llm_provider("openai")

    def test_anthropic_requires_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY is not configured"):
                get_llm_provider("anthropic")

    def test_gemini_requires_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="GEMINI_API_KEY is not configured"):
                get_llm_provider("gemini")


class TestProviderRegistration:
    """Test provider registration."""

    def test_register_and_get_provider(self):
        register_provider("test-mock", MockProvider)
        provider_class = get_provider_class("test-mock")
        assert provider_class == MockProvider
        provider = provider_class()
        assert isinstance(provider, LLMProvider)
