"""LLM settings. They keep the variable names they always had, with no common prefix.

Each field is read from the variable with the same name in upper case (``default_model``
from DEFAULT_MODEL, ``openai_api_key`` from OPENAI_API_KEY, and so on).

The defaults are a model the book store already pulls (for figures) and the Ollama on the
same machine, so the chat answers with no configuration.
"""

from app.core.settings.base import SettingsBase


class LLMSettings(SettingsBase):
    default_model: str = "qwen3.5:9b"
    ollama_base_url: str = "http://localhost:11434"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""  # only the answer test (evals/answers.py) reads it
