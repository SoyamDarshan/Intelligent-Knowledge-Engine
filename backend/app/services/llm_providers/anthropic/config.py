from dataclasses import dataclass, field
from typing import Optional
import os


DEFAULT_MODEL = "claude-3-5-sonnet-20241022"

AVAILABLE_MODELS = [
    "claude-3-5-sonnet-20241022",
    "claude-3-5-haiku-20241022",
    "claude-3-opus-20240229",
    "claude-3-sonnet-20240229",
    "claude-3-haiku-20240307",
]


@dataclass
class AnthropicConfig:
    """Anthropic-specific configuration."""
    api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    base_url: Optional[str] = None
    model: str = DEFAULT_MODEL
    system_prompt: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = 4096
    top_p: float = 1.0
    top_k: Optional[int] = None
    stop_sequences: Optional[list[str]] = None
    
    def to_llm_kwargs(self) -> dict:
        """Convert to kwargs for LangChain ChatAnthropic."""
        kwargs = {
            "api_key": self.api_key,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens or 4096,
            "top_p": self.top_p,
        }
        if self.base_url:
            kwargs["base_url"] = self.base_url
        if self.top_k is not None:
            kwargs["top_k"] = self.top_k
        if self.stop_sequences:
            kwargs["stop_sequences"] = self.stop_sequences
        return kwargs
