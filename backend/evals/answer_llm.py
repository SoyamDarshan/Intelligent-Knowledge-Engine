"""One request to the model under test or the judge, with its time and cost."""

import time
from dataclasses import dataclass
from typing import Any, cast

import litellm
from litellm import ModelResponse

from app.core.settings import settings

_TIMEOUT_SECONDS = 300
# Ollama cuts a prompt that does not fit its context window without saying so. The window is sized
# from the prompt, counting a token per 3 characters (English runs nearer 4) and leaving room for
# the reply. It starts high enough for any answering prompt, so the model is not reloaded between
# questions, and doubles for a judge's long reference.
_CHARS_PER_TOKEN = 3
_REPLY_TOKENS = 4096
_SMALLEST_WINDOW = 16384


@dataclass(frozen=True)
class Reply:
    text: str
    seconds: float
    cost: float | None  # US dollars as LiteLLM prices it; None when it has no price


def ask(model: str, prompt: str, provider: str | None = None) -> Reply:
    """Ask once at temperature 0. ``provider`` pins an OpenRouter model to one provider."""
    extra: dict[str, Any] = {}
    if model.startswith("ollama/"):
        extra["api_base"] = settings.llm.ollama_base_url
        extra["num_ctx"] = _window(prompt)
    elif model.startswith("openrouter/"):
        # The passages are book text: only providers that do not keep or train on them.
        routing: dict[str, Any] = {"data_collection": "deny"}
        if provider:
            routing |= {"order": [provider], "allow_fallbacks": False}
        extra["api_key"] = settings.llm.openrouter_api_key
        extra["extra_body"] = {"provider": routing}
    started = time.perf_counter()
    response = cast(  # not streamed; the declared type also allows a stream
        ModelResponse,
        litellm.completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            timeout=_TIMEOUT_SECONDS,
            **extra,
        ),
    )
    seconds = time.perf_counter() - started
    text = response.choices[0].message.content or ""
    return Reply(text, seconds, response._hidden_params.get("response_cost"))


def _window(prompt: str) -> int:
    window = _SMALLEST_WINDOW
    while window < len(prompt) // _CHARS_PER_TOKEN + _REPLY_TOKENS:
        window *= 2
    return window
