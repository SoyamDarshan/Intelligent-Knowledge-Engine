"""Shared LLM provider components."""

import os

from .capabilities import (
    ANTHROPIC_CAPABILITIES,
    GEMINI_CAPABILITIES,
    OLLAMA_CAPABILITIES,
    OPENAI_CAPABILITIES,
    PROVIDER_CAPABILITIES_CATALOG,
    ModelType,
    ProviderCapabilities,
)

# Supported providers mapping (for catalog)
SUPPORTED_PROVIDERS = {
    "ollama": {
        "requires_api_key": False,
        "capabilities": OLLAMA_CAPABILITIES,
    },
    "openai": {
        "requires_api_key": True,
        "env_var": "OPENAI_API_KEY",
        "capabilities": OPENAI_CAPABILITIES,
    },
    "anthropic": {
        "requires_api_key": True,
        "env_var": "ANTHROPIC_API_KEY",
        "capabilities": ANTHROPIC_CAPABILITIES,
    },
    "gemini": {
        "requires_api_key": True,
        "env_var": "GEMINI_API_KEY",
        "capabilities": GEMINI_CAPABILITIES,
    },
}


def list_provider_catalog() -> dict:
    """Generate provider catalog for API/UI."""
    providers = []

    for provider_id, provider_info in SUPPORTED_PROVIDERS.items():
        capabilities = provider_info["capabilities"]

        # Check availability
        available = True
        if provider_info.get("requires_api_key"):
            env_var = provider_info["env_var"]
            available = bool(os.environ.get(env_var))

        providers.append(
            {
                "id": provider_id,
                "name": capabilities.display_name,
                "available": available,
                "requires_api_key": provider_info.get("requires_api_key", False),
                "models": [m.value for m in capabilities.supported_models],
                "capabilities": capabilities.to_dict(),
            }
        )

    # Default to Ollama (always available)
    return {
        "default_provider": "ollama",
        "default_model": OLLAMA_CAPABILITIES.default_model,
        "providers": providers,
    }


__all__ = [
    "ANTHROPIC_CAPABILITIES",
    "GEMINI_CAPABILITIES",
    "OLLAMA_CAPABILITIES",
    "OPENAI_CAPABILITIES",
    "PROVIDER_CAPABILITIES_CATALOG",
    "SUPPORTED_PROVIDERS",
    "ModelType",
    "ProviderCapabilities",
    "list_provider_catalog",
]
