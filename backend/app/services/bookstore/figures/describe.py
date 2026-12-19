"""Ask a local vision model what the figures on a page show."""

import base64  # noqa: I001 baseline
import time
from typing import Protocol

import httpx

from app.services.bookstore.errors import StoreUnavailable

DEFAULT_MODEL = "qwen3.5:9b"
NO_FIGURE = "NONE"
_PROMPT = (
    "This is a page from a technical book. Describe each diagram or figure on it for a search "
    "index: what it shows, its labelled parts and how they connect, and its caption. State only "
    "what is visible; do not add outside knowledge. At most 150 words. If there is no figure, "
    f"answer {NO_FIGURE}."
)
_RETRY_WAITS = (15, 30, 60, 120)  # seconds


class Describer(Protocol):
    def describe(self, png: bytes) -> str: ...


class OllamaDescriber:
    def __init__(self, url: str, model: str = DEFAULT_MODEL) -> None:
        self._model = model
        self._http = httpx.Client(base_url=url, timeout=900)

    def _generate(self, body: dict[str, object]) -> httpx.Response:
        try:
            return self._http.post("/api/generate", json=body)
        except httpx.HTTPError as error:
            raise StoreUnavailable(f"Ollama: {error}") from error

    def describe(self, png: bytes) -> str:
        body = {
            "model": self._model,
            "prompt": _PROMPT,
            "images": [base64.b64encode(png).decode()],
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 600},
        }
        for wait in _RETRY_WAITS:
            response = self._generate(body)
            if response.status_code == 200 or "dial tcp" not in response.text:
                break
            time.sleep(wait)
        else:
            response = self._generate(body)
        if response.status_code != 200:
            raise StoreUnavailable(f"Ollama ({self._model}): {response.text.strip()}")
        text = str(response.json().get("response", "")).strip()
        if not text:
            raise ValueError("the model gave no answer")
        return text
