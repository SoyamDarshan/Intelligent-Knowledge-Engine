from dataclasses import dataclass, field
from typing import Optional
import os


DEFAULT_MODEL = "gemini-1.5-flash"

AVAILABLE_MODELS = [
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
    "gemini-1.0-pro",
    "gemini-1.0-pro-vision",
    "text-embedding-004",
]


@dataclass
class GeminiConfig:
    """Google Gemini-specific configuration."""
    api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    model: str = DEFAULT_MODEL
    system_prompt: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    top_p: float = 0.95
    top_k: int = 40
    candidate_count: int = 1
    stop_sequences: Optional[list[str]] = None
    
    def to_llm_kwargs(self) -> dict:
        """Convert to kwargs for LangChain ChatGoogleGenerativeAI."""
        return {
            "google_api_key": self.api_key,
            "model": self.model,
            "temperature": self.temperature,
            "max_output_tokens": self.max_tokens,
            "top_p": self.top_p,
            "top_k": self.top_k,
            "convert_system_message_to_human": True,  # Gemini requirement
        }
