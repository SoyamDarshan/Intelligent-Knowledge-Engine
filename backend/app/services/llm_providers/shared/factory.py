"""Provider factory and catalog.

Centralized provider registration, instantiation, and catalog generation.
"""
import os
from typing import Optional
from app.services.llm_providers.shared.provider_base import LLMProvider, ProviderConfig
from app.services.llm_providers.shared.capabilities import (
    ProviderCapabilities,
    PROVIDER_CAPABILITIES_CATALOG,
    OLLAMA_CAPABILITIES,
    OPENAI_CAPABILITIES,
    ANTHROPIC_CAPABILITIES,
    GEMINI_CAPABILITIES,
)


# Provider class registry
_PROVIDER_REGISTRY: dict[str, type[LLMProvider]] = {}


# Supported providers mapping
SUPPORTED_PROVIDERS = {
    "ollama": {
        "module": "app.services.llm_providers.ollama.provider",
        "class": "OllamaProvider",
        "requires_api_key": False,
        "capabilities": OLLAMA_CAPABILITIES,
    },
    "openai": {
        "module": "app.services.llm_providers.openai.provider",
        "class": "OpenAIProvider",
        "requires_api_key": True,
        "env_var": "OPENAI_API_KEY",
        "capabilities": OPENAI_CAPABILITIES,
    },
    "anthropic": {
        "module": "app.services.llm_providers.anthropic.provider",
        "class": "AnthropicProvider",
        "requires_api_key": True,
        "env_var": "ANTHROPIC_API_KEY",
        "capabilities": ANTHROPIC_CAPABILITIES,
    },
    "gemini": {
        "module": "app.services.llm_providers.gemini.provider",
        "class": "GeminiProvider",
        "requires_api_key": True,
        "env_var": "GEMINI_API_KEY",
        "capabilities": GEMINI_CAPABILITIES,
    },
}

REQUIRED_API_KEYS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def register_provider(provider_id: str, provider_class: type[LLMProvider]) -> None:
    """Register a custom provider."""
    _PROVIDER_REGISTRY[provider_id] = provider_class


def get_provider_class(provider_id: str) -> type[LLMProvider]:
    """Get provider class by ID."""
    if provider_id in _PROVIDER_REGISTRY:
        return _PROVIDER_REGISTRY[provider_id]
    
    if provider_id not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unknown provider: {provider_id}")
    
    provider_info = SUPPORTED_PROVIDERS[provider_id]
    module = __import__(provider_info["module"], fromlist=[provider_info["class"]])
    return getattr(module, provider_info["class"])


def get_llm_provider(
    provider_type: str = "ollama",
    model: Optional[str] = None,
    **kwargs
) -> LLMProvider:
    """Create and return an LLM provider instance.
    
    Args:
        provider_type: Provider ID (ollama, openai, anthropic, gemini)
        model: Optional model override
        **kwargs: Additional config parameters
    
    Returns:
        Configured LLMProvider instance
    
    Raises:
        ValueError: If provider unknown or required API key missing
    """
    if provider_type not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unknown provider: {provider_type}")
    
    provider_info = SUPPORTED_PROVIDERS[provider_type]
    
    # Check API key for cloud providers
    if provider_info.get("requires_api_key"):
        env_var = provider_info["env_var"]
        if not os.environ.get(env_var):
            raise ValueError(f"{env_var} is not configured")
    
    # Build config
    capabilities = provider_info["capabilities"]
    config = ProviderConfig(
        model=model or capabilities.default_model,
        **kwargs
    )
    
    # Get provider class and instantiate
    provider_class = get_provider_class(provider_type)
    return provider_class(config)


def list_provider_catalog() -> dict:
    """Generate provider catalog for API/UI.
    
    Returns:
        Dict with provider catalog including availability and capabilities
    """
    providers = []
    
    for provider_id, provider_info in SUPPORTED_PROVIDERS.items():
        capabilities = provider_info["capabilities"]
        
        # Check availability
        available = True
        if provider_info.get("requires_api_key"):
            env_var = provider_info["env_var"]
            available = bool(os.environ.get(env_var))
        
        providers.append({
            "id": provider_id,
            "name": capabilities.display_name,
            "available": available,
            "requires_api_key": provider_info.get("requires_api_key", False),
            "models": [m.value for m in capabilities.supported_models],
            "capabilities": capabilities.to_dict(),
        })
    
    # Default to Ollama (always available)
    return {
        "default_provider": "ollama",
        "default_model": OLLAMA_CAPABILITIES.default_model,
        "providers": providers,
    }
