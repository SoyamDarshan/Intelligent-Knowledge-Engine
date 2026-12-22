"""Centralized provider capability definitions.

Single source of truth for all provider capabilities.
Used by factory, UI, and provider implementations.
"""

from dataclasses import dataclass, field
from enum import Enum

from app.core.settings import settings


class ModelType(Enum):
    """Types of models a provider can serve."""

    CHAT = "chat"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    AUDIO_TRANSCRIPTION = "audio_transcription"
    AUDIO_GENERATION = "audio_generation"


@dataclass
class ProviderCapabilities:
    """Complete capability profile for a provider."""

    provider_id: str
    display_name: str
    supported_models: list[ModelType] = field(default_factory=list)
    supports_streaming: bool = True
    supports_embeddings: bool = False
    supports_function_calling: bool = False
    supports_vision: bool = False
    max_context_window: int = 4096
    default_model: str = ""

    def to_dict(self) -> dict:
        """Convert to dict for API/UI serialization."""
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "supported_models": [m.value for m in self.supported_models],
            "supports_streaming": self.supports_streaming,
            "supports_embeddings": self.supports_embeddings,
            "supports_function_calling": self.supports_function_calling,
            "supports_vision": self.supports_vision,
            "max_context_window": self.max_context_window,
            "default_model": self.default_model,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProviderCapabilities":
        """Create from dict (for API/UI deserialization)."""
        return cls(
            provider_id=data["provider_id"],
            display_name=data["display_name"],
            supported_models=[ModelType(m) for m in data.get("supported_models", [])],
            supports_streaming=data.get("supports_streaming", True),
            supports_embeddings=data.get("supports_embeddings", False),
            supports_function_calling=data.get("supports_function_calling", False),
            supports_vision=data.get("supports_vision", False),
            max_context_window=data.get("max_context_window", 4096),
            default_model=data.get("default_model", ""),
        )


# ============================================================================
# PROVIDER CAPABILITY DEFINITIONS
# ============================================================================

OLLAMA_CAPABILITIES = ProviderCapabilities(
    provider_id="ollama",
    display_name="Ollama (local)",
    supported_models=[ModelType.CHAT, ModelType.EMBEDDING],
    supports_streaming=True,
    supports_embeddings=True,
    supports_function_calling=False,
    supports_vision=False,
    max_context_window=8192,
    default_model=settings.llm.default_model,  # DEFAULT_MODEL
)

OPENAI_CAPABILITIES = ProviderCapabilities(
    provider_id="openai",
    display_name="OpenAI",
    supported_models=[
        ModelType.CHAT,
        ModelType.EMBEDDING,
        ModelType.IMAGE_GENERATION,
        ModelType.AUDIO_TRANSCRIPTION,
    ],
    supports_streaming=True,
    supports_embeddings=True,
    supports_function_calling=True,
    supports_vision=True,
    max_context_window=128000,
    default_model="gpt-4o-mini",
)

ANTHROPIC_CAPABILITIES = ProviderCapabilities(
    provider_id="anthropic",
    display_name="Anthropic",
    supported_models=[ModelType.CHAT],
    supports_streaming=True,
    supports_embeddings=False,
    supports_function_calling=True,
    supports_vision=True,
    max_context_window=200000,
    default_model="claude-3-5-sonnet-20241022",
)

GEMINI_CAPABILITIES = ProviderCapabilities(
    provider_id="gemini",
    display_name="Google Gemini",
    supported_models=[ModelType.CHAT, ModelType.EMBEDDING, ModelType.IMAGE_GENERATION],
    supports_streaming=True,
    supports_embeddings=True,
    supports_function_calling=True,
    supports_vision=True,
    max_context_window=1000000,
    default_model="gemini-1.5-flash",
)


# Catalog for factory and API
PROVIDER_CAPABILITIES_CATALOG = {
    "ollama": OLLAMA_CAPABILITIES,
    "openai": OPENAI_CAPABILITIES,
    "anthropic": ANTHROPIC_CAPABILITIES,
    "gemini": GEMINI_CAPABILITIES,
}
