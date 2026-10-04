from dataclasses import dataclass, field
from typing import Optional

DEFAULT_MODEL = "llama3.2:3b"

AVAILABLE_MODELS = [
    "llama3.2:3b",
    "llama3.2:1b",
    "llama3.1:8b",
    "llama3.1:70b",
    "mistral:7b",
    "mistral:latest",
    "codellama:7b",
    "codellama:13b",
    "phi3:mini",
    "phi3:medium",
    "nomic-embed-text",  # embedding model
]


@dataclass
class OllamaConfig:
    """Ollama-specific configuration."""
    base_url: str = field(default_factory=lambda: "http://localhost:11434")
    model: str = DEFAULT_MODEL
    system_prompt: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    keep_alive: str = "5m"  # Keep model loaded for 5 minutes
    num_ctx: int = 8192  # Context window
    num_predict: Optional[int] = None
    top_k: int = 40
    top_p: float = 0.9
    repeat_penalty: float = 1.1
    
    def to_llm_kwargs(self) -> dict:
        """Convert to kwargs for LangChain ChatOllama."""
        return {
            "base_url": self.base_url,
            "model": self.model,
            "temperature": self.temperature,
            "num_ctx": self.num_ctx,
            "num_predict": self.num_predict,
            "top_k": self.top_k,
            "top_p": self.top_p,
            "repeat_penalty": self.repeat_penalty,
            "keep_alive": self.keep_alive,
        }
