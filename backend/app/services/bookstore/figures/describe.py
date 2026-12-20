"""Ask a local vision model what the figures on a page show."""

import base64
import time
from typing import Protocol

import httpx

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.figures.prompts import CURRENT, NO_FIGURE, PROMPTS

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

    def describe(self, png: bytes) -> str: ...


class OllamaDescriber:
    def __init__(
        self, url: str, model: str = DEFAULT_MODEL, prompt_version: str = PROMPT_VERSION
    ) -> None:
        if prompt_version not in PROMPTS:
            raise ValueError(f"no prompt version {prompt_version!r}; have {', '.join(PROMPTS)}")
        self.model = model
        self.prompt_version = prompt_version
        self._http = httpx.Client(base_url=url, timeout=900)

    def _generate(self, body: dict[str, object]) -> httpx.Response:
        try:
            return self._http.post("/api/generate", json=body)
        except httpx.HTTPError as error:
            raise StoreUnavailable(f"Ollama: {error}") from error

    def describe(self, png: bytes) -> str:
        body = {
            "model": self.model,
            "prompt": PROMPTS[self.prompt_version],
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
        text = str(response.json().get("response", "")).strip()
        if not text:
            raise ValueError("the model gave no answer")
        return text
