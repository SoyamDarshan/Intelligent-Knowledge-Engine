"""LLM service - unified interface using provider factory."""
from typing import AsyncGenerator
from app.services.llm_providers.shared.factory import get_llm_provider, list_provider_catalog
from app.services.llm_providers.shared.provider_base import LLMProvider
from app.core.config import settings


async def get_llm_response(
    prompt: str,
    history: list,
    provider: str = "ollama",
    model: str = None
) -> AsyncGenerator[str, None]:
    """Get streaming response from LLM provider.
    
    Args:
        prompt: User's prompt
        history: Conversation history
        provider: Provider ID (ollama, openai, anthropic, gemini)
        model: Optional model override
    
    Yields:
        Response chunks as strings
    """
    llm_provider = get_llm_provider(provider_type=provider, model=model)
    async for chunk in llm_provider.chat_stream(prompt, history):
        yield chunk


def get_provider_catalog() -> dict:
    """Get provider catalog for API/UI."""
    return list_provider_catalog()


# Backward compatibility
def get_llm_provider_legacy(provider_type: str = "ollama", model: str = None) -> LLMProvider:
    """Legacy function for backward compatibility."""
    return get_llm_provider(provider_type=provider_type, model=model)
