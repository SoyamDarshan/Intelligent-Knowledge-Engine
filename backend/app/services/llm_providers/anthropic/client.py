
from langchain_anthropic import ChatAnthropic
from langchain_core.embeddings import Embeddings
from app.core.config import settings

from .config import AnthropicConfig, DEFAULT_MODEL


class AnthropicClient:
    """Anthropic client wrapper with extended functionality."""
    
    def __init__(self, config: AnthropicConfig = None):
        self.config = config or AnthropicConfig()
        self._chat_model = None
    
    @property
    def chat_model(self) -> ChatAnthropic:
        if self._chat_model is None:
            self._chat_model = ChatAnthropic(**self.config.to_llm_kwargs())
        return self._chat_model
    
    def get_embeddings(self) -> Embeddings:
        """Anthropic doesn't provide embeddings - use a different provider."""
        raise NotImplementedError("Anthropic does not provide embeddings. Use OpenAI or Ollama for embeddings.")
    
    async def list_models(self) -> list[str]:
        """List available models from Anthropic API."""
        import httpx
        headers = {"x-api-key": self.config.api_key, "anthropic-version": "2023-06-01"}
        async with httpx.AsyncClient() as client:
            response = await client.get("https://api.anthropic.com/v1/models", headers=headers)
            response.raise_for_status()
            data = response.json()
            return [m["id"] for m in data.get("data", [])]
    
    def with_config(self, **kwargs) -> "AnthropicClient":
        """Create a new client with updated config."""
        new_config = AnthropicConfig(
            api_key=kwargs.get("api_key", self.config.api_key),
            base_url=kwargs.get("base_url", self.config.base_url),
            model=kwargs.get("model", self.config.model),
            temperature=kwargs.get("temperature", self.config.temperature),
            max_tokens=kwargs.get("max_tokens", self.config.max_tokens),
        )
        return AnthropicClient(new_config)


default_client = AnthropicClient()