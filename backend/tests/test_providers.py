"""Tests for provider capabilities and LiteLLM integration."""

import pytest  # noqa: I001 baseline

from app.services.llm import get_llm_provider_legacy, get_llm_response
from app.services.llm_providers.shared.capabilities import (
    ANTHROPIC_CAPABILITIES,
    GEMINI_CAPABILITIES,
    OLLAMA_CAPABILITIES,
    OPENAI_CAPABILITIES,
    PROVIDER_CAPABILITIES_CATALOG,
    ModelType,
)
from tests.conftest import ProviderConfig


class TestProviderConfig:
    """Test ProviderConfig from conftest."""

    def test_ollama_config(self):
        config = ProviderConfig(
            base_url="http://localhost:11434",
            model="llama3.2:3b",
            temperature=0.7,
            extra_params={"num_ctx": 8192},
        )
        assert config.base_url == "http://localhost:11434"
        assert config.model == "llama3.2:3b"
        assert config.temperature == 0.7

    def test_openai_config(self):
        config = ProviderConfig(
            model="gpt-4o",
            temperature=0.5,
            extra_params={"api_key": "test-key", "max_tokens": 1000},
        )
        assert config.model == "gpt-4o"
        assert config.temperature == 0.5

    def test_anthropic_config(self):
        config = ProviderConfig(
            model="claude-3-opus-20240229",
            temperature=0.7,
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "claude-3-opus-20240229"

    def test_gemini_config(self):
        config = ProviderConfig(
            model="gemini-1.5-pro",
            temperature=0.3,
            extra_params={"api_key": "test-key"},
        )
        assert config.model == "gemini-1.5-pro"


class TestCapabilities:
    """Test provider capabilities definitions."""

    def test_ollama_capabilities(self):
        caps = OLLAMA_CAPABILITIES
        assert caps.display_name == "Ollama (local)"
        assert caps.provider_id == "ollama"
        assert ModelType.CHAT in caps.supported_models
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


class TestLiteLLMIntegration:
    """Test LiteLLM integration."""

    def test_get_llm_provider_legacy_returns_wrapper(self):
        wrapper = get_llm_provider_legacy("ollama")
        assert wrapper is not None
        assert hasattr(wrapper, "chat_stream")

    def test_get_llm_provider_legacy_all_providers(self):
        for provider in ["ollama", "openai", "anthropic", "gemini"]:
            wrapper = get_llm_provider_legacy(provider)
            assert wrapper is not None
            assert hasattr(wrapper, "chat_stream")

    def test_unknown_provider_raises(self):
        # get_llm_provider_legacy returns a wrapper; error is raised when chat_stream is called
        wrapper = get_llm_provider_legacy("unknown")
        import asyncio

        async def test():
            try:
                async for _ in wrapper.chat_stream("test", []):
                    pass
            except ValueError as e:
                assert "Unknown provider" in str(e)
                return
            raise AssertionError("Expected ValueError")

        asyncio.run(test())

    @pytest.mark.asyncio
    async def test_get_llm_response_unknown_provider(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            async for _ in get_llm_response("test", [], provider="unknown"):
                pass

    @pytest.mark.asyncio
    async def test_get_llm_response_ollama_model_format(self):
        """Test that Ollama model format is correct."""
        # Just test the model string construction, don't actually call LLM
        from app.services.llm import PROVIDER_TO_LITELLM

        model = PROVIDER_TO_LITELLM["ollama"]("llama3.2:3b")
        assert model == "ollama/llama3.2:3b"

    @pytest.mark.asyncio
    async def test_get_llm_response_openai_model_format(self):
        """Test that OpenAI model format is correct."""
        from app.services.llm import PROVIDER_TO_LITELLM

        model = PROVIDER_TO_LITELLM["openai"]("gpt-4o-mini")
        assert model == "openai/gpt-4o-mini"

    @pytest.mark.asyncio
    async def test_get_llm_response_anthropic_model_format(self):
        """Test that Anthropic model format is correct."""
        from app.services.llm import PROVIDER_TO_LITELLM

        model = PROVIDER_TO_LITELLM["anthropic"]("claude-3-5-sonnet-20241022")
        assert model == "anthropic/claude-3-5-sonnet-20241022"

    @pytest.mark.asyncio
    async def test_get_llm_response_gemini_model_format(self):
        """Test that Gemini model format is correct."""
        from app.services.llm import PROVIDER_TO_LITELLM

        model = PROVIDER_TO_LITELLM["gemini"]("gemini-1.5-flash")
        assert model == "gemini/gemini-1.5-flash"
