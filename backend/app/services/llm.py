"""LLM service - unified interface using LiteLLM."""

from collections.abc import AsyncGenerator  # noqa: I001 baseline
from typing import Any, cast

from litellm import CustomStreamWrapper, ModelResponse, acompletion

from app.core.settings import settings
from app.services.llm_providers.shared import list_provider_catalog

# Map our provider IDs to LiteLLM model string format
PROVIDER_TO_LITELLM = {
    "ollama": lambda m: f"ollama/{m or settings.llm.default_model}",
    "openai": lambda m: f"openai/{m or 'gpt-4o-mini'}",
    "anthropic": lambda m: f"anthropic/{m or 'claude-3-5-sonnet-20241022'}",
    "gemini": lambda m: f"gemini/{m or 'gemini-1.5-flash'}",
}


async def get_llm_response(
    prompt: str, history: list, provider: str = "ollama", model: str | None = None
) -> AsyncGenerator[str, None]:
    """Get streaming response from LLM provider via LiteLLM.

    Args:
        prompt: User's prompt
        history: Conversation history
        provider: Provider ID (ollama, openai, anthropic, gemini)
        model: Optional model override

    Yields:
        Response chunks as strings
    """
    if provider not in PROVIDER_TO_LITELLM:
        raise ValueError(f"Unknown provider: {provider}")

    litellm_model = PROVIDER_TO_LITELLM[provider](model)

    # Build messages from history + current prompt
    messages = [*history, {"role": "user", "content": prompt}]

    # Ollama runs where OLLAMA_BASE_URL says (the host, also when the backend is in Docker).
    extra = {"api_base": settings.llm.ollama_base_url} if provider == "ollama" else {}
    response = await acompletion(
        model=litellm_model,
        messages=messages,
        stream=True,
        **extra,
        # LiteLLM provides built-in:
        # - Retries (3x exponential backoff default)
        # - Cost tracking (response._hidden_params["response_cost"])
        # - Standardized error handling
    )

    # stream=True gives a CustomStreamWrapper; the declared type also allows ModelResponse.
    async for chunk in cast(CustomStreamWrapper, response):
        if content := chunk.choices[0].delta.content:
            yield content


async def ask_once(
    messages: list[dict[str, str]], provider: str = "ollama", model: str | None = None
) -> str:
    """One short reply of the model, not streamed and not retried.

    Raises ValueError for an unknown provider; errors of the call are not caught.
    """
    if provider not in PROVIDER_TO_LITELLM:
        raise ValueError(f"Unknown provider: {provider}")

    # think=False: a reasoning model would spend the few tokens on thinking.
    extra: dict[str, Any] = (
        {"api_base": settings.llm.ollama_base_url, "think": False} if provider == "ollama" else {}
    )
    response = await acompletion(
        model=PROVIDER_TO_LITELLM[provider](model),
        messages=messages,
        temperature=0,
        max_tokens=100,
        timeout=60,
        num_retries=0,
        **extra,
    )

    # Without stream=True this is a ModelResponse; the declared type also allows the wrapper.
    return cast(ModelResponse, response).choices[0].message.content or ""


def get_provider_catalog() -> dict:
    """Get provider catalog for API/UI."""
    return list_provider_catalog()


# Backward compatibility
def get_llm_provider_legacy(provider_type: str = "ollama", model: str | None = None):
    """Legacy function for backward compatibility.

    Returns a simple object with chat_stream method for existing code.
    """

    class LiteLLMWrapper:
        def __init__(self, provider: str, model: str | None):
            self.provider = provider
            self.model = model

        async def chat_stream(self, prompt: str, history: list) -> AsyncGenerator[str, None]:
            async for chunk in get_llm_response(prompt, history, self.provider, self.model):
                yield chunk

    return LiteLLMWrapper(provider_type, model)
