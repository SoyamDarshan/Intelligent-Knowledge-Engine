"""Ask a local vision model what the figures on a page show."""

import base64
import time
from typing import Protocol

import httpx

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.prompts import CURRENT, NEEDS_TEXT, NO_FIGURE, PROMPTS
from app.services.bookstore.figures.text.context import PageText

DEFAULT_MODEL = "qwen3.5:9b"
PROMPT_VERSION = CURRENT
__all__ = ["DEFAULT_MODEL", "NO_FIGURE", "PROMPT_VERSION", "Describer", "OllamaDescriber"]

# Waits between tries, in seconds: at most 225 s of waiting for one page, then the run stops.
_RETRY_WAITS = (15, 30, 60, 120)
# A server error is worth a retry. So is any answer that names a socket or graphics-card
# problem: they pass once another job lets go of the card or Windows frees its sockets.
_TRANSIENT = ("dial tcp", "cuda", "out of memory", "cublas")


def _transient(response: httpx.Response) -> bool:
    if response.status_code == 200:
        return False
    text = response.text.lower()
    return response.status_code >= 500 or any(mark in text for mark in _TRANSIENT)


class Describer(Protocol):
    model: str
    prompt_version: str
    used_version: str  # the version that wrote the last answer

    def version_for(self, context: PageText | None) -> str:
        """The prompt version a call with this text would really use."""
        ...

    def describe(self, png: bytes, context: PageText | None = None) -> str: ...


class OllamaDescriber:
    def __init__(
        self, url: str, model: str = DEFAULT_MODEL, prompt_version: str = PROMPT_VERSION
    ) -> None:
        if prompt_version not in PROMPTS:
            raise ValueError(f"no prompt version {prompt_version!r}; have {', '.join(PROMPTS)}")
        self.model = model
        self.prompt_version = prompt_version
        self.used_version = prompt_version
        self.last_prompt_tokens = 0  # what the last answer's prompt cost, to watch the window
        self._http = httpx.Client(base_url=url, timeout=900)

    def _generate(self, body: dict[str, object]) -> httpx.Response:
        try:
            return self._http.post("/api/generate", json=body)
        except httpx.HTTPError as error:
            raise StoreUnavailable(f"Ollama: {error}") from error

    def version_for(self, context: PageText | None) -> str:
        """A version that takes the book's text falls back when the page has no usable text."""
        if self.prompt_version in NEEDS_TEXT and not (context and context.usable):
            return NEEDS_TEXT[self.prompt_version]
        return self.prompt_version

    def _prompt(self, context: PageText | None) -> str:
        prompt = PROMPTS[self.version_for(context)]
        if context and context.usable and self.prompt_version in NEEDS_TEXT:
            return f"{prompt}\n\nWHAT THE BOOK SAYS ABOUT THIS PAGE\n\n{context.text}"
        return prompt

    def describe(self, png: bytes, context: PageText | None = None) -> str:
        """Ask once; where a version that reads the book's text says there is no picture, ask
        again without the text, so that a page counts as having none only if both agree."""
        self.used_version = self.version_for(context)
        answer = self._ask(png, self._prompt(context))
        if answer == NO_FIGURE and self.used_version in NEEDS_TEXT:
            self.used_version = NEEDS_TEXT[self.used_version]
            answer = self._ask(png, PROMPTS[self.used_version])
        return answer

    def _ask(self, png: bytes, prompt: str) -> str:
        body = {
            "model": self.model,
            "prompt": prompt,
            "images": [base64.b64encode(png).decode()],
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 600},
        }
        for wait in _RETRY_WAITS:
            response = self._generate(body)
            if not _transient(response):
                break
            time.sleep(wait)
        else:
            response = self._generate(body)
        if response.status_code != 200:
            raise StoreUnavailable(f"Ollama ({self.model}): {response.text.strip()}")
        self.last_prompt_tokens = int(response.json().get("prompt_eval_count") or 0)
        text = str(response.json().get("response", "")).strip()
        if not text:
            raise ValueError("the model gave no answer")
        return text
