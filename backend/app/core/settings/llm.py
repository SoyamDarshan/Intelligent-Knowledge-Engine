"""LLM settings. They keep the variable names they always had, with no common prefix.

Each field is read from the variable with the same name in upper case (``default_model``
from DEFAULT_MODEL, ``openai_api_key`` from OPENAI_API_KEY, and so on).
"""

from app.core.settings.base import SettingsBase


class LLMSettings(SettingsBase):
    default_model: str = "llama3.2:3b"
    ollama_base_url: str = "http://ollama:11434"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
