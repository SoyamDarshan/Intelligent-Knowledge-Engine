"""Tests for provider catalog and LiteLLM integration."""

import os  # noqa: I001 baseline
from unittest.mock import patch

import pytest

from app.core.settings import settings
from app.services.llm import get_llm_provider_legacy, get_llm_response
from app.services.llm_providers.shared import list_provider_catalog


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
        assert catalog["default_model"] == settings.llm.default_model

    def test_default_provider_is_ollama(self):
        catalog = list_provider_catalog()
        assert catalog["default_provider"] == "ollama"


class TestLLMIntegration:
    """Test LiteLLM integration."""

    def test_get_llm_provider_legacy_returns_wrapper(self):
        wrapper = get_llm_provider_legacy("ollama")
        assert wrapper is not None
        assert hasattr(wrapper, "chat_stream")

    def test_get_llm_provider_legacy_openai(self):
        wrapper = get_llm_provider_legacy("openai")
        assert wrapper is not None

    def test_get_llm_provider_legacy_anthropic(self):
        wrapper = get_llm_provider_legacy("anthropic")
        assert wrapper is not None

    def test_get_llm_provider_legacy_gemini(self):
        wrapper = get_llm_provider_legacy("gemini")
        assert wrapper is not None

    def test_unknown_provider_raises_on_use(self):
        """Unknown provider should raise when chat_stream is called."""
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

    def test_cloud_providers_require_api_key_in_catalog(self):
        """Test that cloud providers show as unavailable without API keys."""
        with patch.dict(os.environ, {}, clear=True):
            catalog = list_provider_catalog()
            for provider in catalog["providers"]:
                if provider["id"] in ["openai", "anthropic", "gemini"]:
                    assert provider["available"] is False
                else:
                    assert provider["available"] is True

    def test_cloud_providers_available_with_api_key(self):
        """Test that cloud providers show as available with API keys."""
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "test-key",
                "ANTHROPIC_API_KEY": "test-key",
                "GEMINI_API_KEY": "test-key",
            },
        ):
            catalog = list_provider_catalog()
            for provider in catalog["providers"]:
                assert provider["available"] is True


class TestChatModelSettings:
    """The chat uses DEFAULT_MODEL and OLLAMA_BASE_URL, so it answers without other setup."""

    @staticmethod
    async def _call(monkeypatch, provider, model=None):
        seen = {}

        async def fake_stream():
            return
            yield

        async def fake_acompletion(**kwargs):
            seen.update(kwargs)
            return fake_stream()

        monkeypatch.setattr("app.services.llm.acompletion", fake_acompletion)
        async for _ in get_llm_response("hi", [], provider, model):
            pass
        return seen

    @pytest.mark.asyncio
    async def test_ollama_uses_configured_model_and_address(self, monkeypatch):
        seen = await self._call(monkeypatch, "ollama")
        assert seen["model"] == f"ollama/{settings.llm.default_model}"
        assert seen["api_base"] == settings.llm.ollama_base_url

    @pytest.mark.asyncio
    async def test_a_chosen_model_wins(self, monkeypatch):
        seen = await self._call(monkeypatch, "ollama", "mistral")
        assert seen["model"] == "ollama/mistral"

    @pytest.mark.asyncio
    async def test_cloud_providers_get_no_ollama_address(self, monkeypatch):
        seen = await self._call(monkeypatch, "gemini")
        assert "api_base" not in seen

    def test_catalog_default_is_the_configured_model(self):
        ollama = next(p for p in list_provider_catalog()["providers"] if p["id"] == "ollama")
        assert ollama["capabilities"]["default_model"] == settings.llm.default_model
