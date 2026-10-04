from dataclasses import dataclass, field
from typing import Optional
import os


DEFAULT_MODEL = "gpt-4o-mini"

AVAILABLE_MODELS = [
    "gpt-4o",
    "gpt-4o-mini",
    "gpt-4-turbo",
    "gpt-4",
    "gpt-3.5-turbo",
    "o1-preview",
    "o1-mini",
    "text-embedding-3-large",
    "text-embedding-3-small",
    "text-embedding-ada-002",
]


@dataclass
class OpenAIConfig:
    """OpenAI-specific configuration."""
    api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    base_url: Optional[str] = None  # For Azure or compatible APIs
    organization: Optional[str] = field(default_factory=lambda: os.getenv("OPENAI_ORG_ID", ""))
    model: str = DEFAULT_MODEL
    system_prompt: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    seed: Optional[int] = None
    response_format: Optional[dict] = None  # For JSON mode
    
    def to_llm_kwargs(self) -> dict:
        """Convert to kwargs for LangChain ChatOpenAI."""
        kwargs = {
            "api_key": self.api_key,
            "model": self.model,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "frequency_penalty": self.frequency_penalty,
            "presence_penalty": self.presence_penalty,
        }
        if self.base_url:
            kwargs["base_url"] = self.base_url
        if self.organization:
            kwargs["organization"] = self.organization
        if self.max_tokens:
            kwargs["max_tokens"] = self.max_tokens
        if self.seed is not None:
            kwargs["seed"] = self.seed
        if self.response_format:
            kwargs["model_kwargs"] = {"response_format": self.response_format}
        return kwargs
