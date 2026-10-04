"""Base classes for LLM providers."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Optional


@dataclass
class ProviderConfig:
    """Universal configuration for all providers.
    
    Uses extra_params for provider-specific settings to avoid
    subclass explosion while keeping type hints.
    """
    model: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    base_url: Optional[str] = None  # For Ollama/local providers
    extra_params: dict = field(default_factory=dict)
    
    def to_llm_kwargs(self) -> dict:
        """Convert to kwargs for LangChain LLM initialization."""
        kwargs = {
            "model": self.model,
            "temperature": self.temperature,
        }
        if self.max_tokens:
            kwargs["max_tokens"] = self.max_tokens
        if self.base_url:
            kwargs["base_url"] = self.base_url
        kwargs.update(self.extra_params)
        return kwargs


class LLMProvider(ABC):
    """Abstract base class for all LLM providers.
    
    All providers must implement:
    - chat_stream: Core streaming chat interface
    - get_capabilities: Return ProviderCapabilities for this provider
    """
    
    def __init__(self, config: ProviderConfig):
        self.config = config
    
    @abstractmethod
    async def chat_stream(self, prompt: str, history: list) -> AsyncGenerator[str, None]:
        """Stream chat responses."""
        pass
    
    @abstractmethod
    def get_capabilities(self) -> 'ProviderCapabilities':
        """Return capability profile for this provider."""
        pass
    
    def get_default_model(self) -> str:
        """Get the default model for this provider."""
        return self.config.model
