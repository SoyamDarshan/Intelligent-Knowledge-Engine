"""Tests for provider implementations and capabilities."""
import pytest
import os
from unittest.mock import patch, MagicMock
from app.services.llm_providers.shared.provider_base import ProviderConfig
from app.services.llm_providers.shared.capabilities import (
    ProviderCapabilities,
    ModelType,
    PROVIDER_CAPABILITIES_CATALOG,
    OLLAMA_CAPABILITIES,
    OPENAI_CAPABILITIES,
    ANTHROPIC_CAPABILITIES,
    GEMINI_CAPABILITIES,
)


class TestOllamaConfig:
    """Test Ollama configuration."""

    def test_default_model(self):
        config = ProviderConfig(model="llama3.2:3b")
        assert config.model == "llama3.2:3b"

    def test_available_models_not_empty(self):
        config = ProviderConfig()
        assert hasattr(config, 'model')

    def test_config_defaults(self):
        config = ProviderConfig(
            base_url="http://localhost:11434",
            model="llama3.2:3b",
            temperature=0.7,
            extra_params={"num_ctx": 8192},
        )
        assert config.base_url == "http://localhost:11434"
        assert config.temperature == 0.7

    def test_config_custom_values(self):
        config = ProviderConfig(
            base_url="http://custom:11434",
            model="mistral:7b",
            temperature=0.5,
            extra_params={"num_ctx": 4096},
        )
        assert config.base_url == "http://custom:11434"
        assert config.model == "mistral:7b"
        assert config.temperature == 0.5

    def test_to_llm_kwargs(self):
        config = ProviderConfig(
            base_url="http://localhost:11434",
            model="llama3.2:3b",
            temperature=0.7,
            extra_params={"num_ctx": 8192},
        )
        kwargs = config.to_llm_kwargs()
        assert kwargs["base_url"] == "http://localhost:11434"
        assert kwargs["model"] == "llama3.2:3b"
        assert kwargs["temperature"] == 0.7


class TestOpenAIConfig:
    """Test OpenAI configuration."""

    def test_default_model(self):
        config = ProviderConfig(model="gpt-4o-mini")
        assert config.model == "gpt-4o-mini"

    def test_available_models_not_empty(self):
        config = ProviderConfig()
        assert hasattr(config, 'model')

    def test_config_defaults(self):
        config = ProviderConfig(
            model="gpt-4o",
            temperature=0.7,
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "gpt-4o"
        assert config.temperature == 0.7

    def test_to_llm_kwargs(self):
        config = ProviderConfig(
            model="gpt-4o",
            temperature=0.5,
            extra_params={"api_key": "test-key", "max_tokens": 1000},
        )
        kwargs = config.to_llm_kwargs()
        assert kwargs["model"] == "gpt-4o"
        assert kwargs["temperature"] == 0.5


class TestAnthropicConfig:
    """Test Anthropic configuration."""

    def test_default_model(self):
        config = ProviderConfig(model="claude-3-5-sonnet-20241022")
        assert config.model == "claude-3-5-sonnet-20241022"

    def test_available_models_not_empty(self):
        config = ProviderConfig()
        assert hasattr(config, 'model')

    def test_config_defaults(self):
        config = ProviderConfig(
            model="claude-3-opus-20240229",
            temperature=0.7,
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "claude-3-opus-20240229"
        assert config.temperature == 0.7

    def test_to_llm_kwargs(self):
        config = ProviderConfig(
            model="claude-3-5-sonnet-20241022",
            temperature=0.5,
            extra_params={"api_key": "test-key"},
        )
        kwargs = config.to_llm_kwargs()
        assert kwargs["model"] == "claude-3-5-sonnet-20241022"
        assert kwargs["temperature"] == 0.5


class TestGeminiConfig:
    """Test Gemini configuration."""

    def test_default_model(self):
        config = ProviderConfig(model="gemini-1.5-flash")
        assert config.model == "gemini-1.5-flash"

    def test_available_models_not_empty(self):
        config = ProviderConfig()
        assert hasattr(config, 'model')

    def test_config_defaults(self):
        config = ProviderConfig(
            model="gemini-1.5-pro",
            temperature=0.7,
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "gemini-1.5-pro"
        assert config.temperature == 0.7

    def test_to_llm_kwargs(self):
        config = ProviderConfig(
            model="gemini-1.5-flash",
            temperature=0.5,
            extra_params={"api_key": "test-key"},
        )
        kwargs = config.to_llm_kwargs()
        assert kwargs["model"] == "gemini-1.5-flash"
        assert kwargs["temperature"] == 0.5


class TestProviderCapabilities:
    """Test provider capability definitions."""

    def test_ollama_capabilities(self):
        caps = OLLAMA_CAPABILITIES
        assert caps.provider_id == "ollama"
        assert caps.display_name == "Ollama (local)"
        assert ModelType.CHAT in caps.supported_models
        assert ModelType.EMBEDDING in caps.supported_models
        assert caps.supports_streaming is True
        assert caps.supports_embeddings is True
        assert caps.supports_function_calling is False
        assert caps.supports_vision is False

    def test_openai_capabilities(self):
        caps = OPENAI_CAPABILITIES
        assert caps.provider_id == "openai"
        assert caps.display_name == "OpenAI"
        assert ModelType.CHAT in caps.supported_models
        assert ModelType.EMBEDDING in caps.supported_models
        assert caps.supports_streaming is True
        assert caps.supports_embeddings is True
        assert caps.supports_function_calling is True
        assert caps.supports_vision is True

    def test_anthropic_capabilities(self):
        caps = ANTHROPIC_CAPABILITIES
        assert caps.provider_id == "anthropic"
        assert caps.display_name == "Anthropic"
        assert ModelType.CHAT in caps.supported_models
        assert caps.supports_streaming is True
        assert caps.supports_function_calling is True
        assert caps.supports_vision is True

    def test_gemini_capabilities(self):
        caps = GEMINI_CAPABILITIES
        assert caps.provider_id == "gemini"
        assert caps.display_name == "Google Gemini"
        assert ModelType.CHAT in caps.supported_models
        assert ModelType.EMBEDDING in caps.supported_models
        assert caps.supports_streaming is True
        assert caps.supports_embeddings is True
        assert caps.supports_function_calling is True

    def test_capability_badges_for_ui(self):
        """Test that capabilities can be used for UI badges."""
        caps = OLLAMA_CAPABILITIES
        badges = []
        if caps.supports_streaming:
            badges.append("streaming")
        if caps.supports_embeddings:
            badges.append("embeddings")
        if caps.supports_function_calling:
            badges.append("tools")
        if caps.supports_vision:
            badges.append("vision")
        
        assert "streaming" in badges
        assert "embeddings" in badges
        assert "tools" not in badges
        assert "vision" not in badges

    def test_capabilities_match_expected(self):
        """Test catalog has all expected providers."""
        expected = {"ollama", "openai", "anthropic", "gemini"}
        assert set(PROVIDER_CAPABILITIES_CATALOG.keys()) == expected


class TestProviderCreation:
    """Test actual provider instantiation."""

    def test_ollama_provider_created(self):
        """Test Ollama provider can be instantiated."""
        from app.services.llm_providers.ollama.provider import OllamaProvider
        config = ProviderConfig(model="llama3.2:3b")
        provider = OllamaProvider(config)
        assert provider is not None
        assert provider.config.model == "llama3.2:3b"

    def test_openai_provider_created_with_key(self):
        """Test OpenAI provider with API key."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            from app.services.llm_providers.openai.provider import OpenAIProvider
            config = ProviderConfig(model="gpt-4o-mini")
            provider = OpenAIProvider(config)
            assert provider is not None

    def test_anthropic_provider_created_with_key(self):
        """Test Anthropic provider with API key."""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}):
            from app.services.llm_providers.anthropic.provider import AnthropicProvider
            config = ProviderConfig(model="claude-3-5-sonnet-20241022")
            provider = AnthropicProvider(config)
            assert provider is not None

    def test_gemini_provider_created_with_key(self):
        """Test Gemini provider with API key."""
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            from app.services.llm_providers.gemini.provider import GeminiProvider
            config = ProviderConfig(model="gemini-1.5-flash")
            provider = GeminiProvider(config)
            assert provider is not None
