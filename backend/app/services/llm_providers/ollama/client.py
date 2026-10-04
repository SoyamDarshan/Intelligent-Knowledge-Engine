from langchain_ollama import ChatOllama
from langchain_core.embeddings import Embeddings

from .config import OllamaConfig


class OllamaClient:
    """Ollama client wrapper with extended functionality."""
    
    def __init__(self, config: OllamaConfig = None):
        self.config = config or OllamaConfig()
        self._chat_model = None
        self._embeddings = None
    
    @property
    def chat_model(self) -> ChatOllama:
        if self._chat_model is None:
            self._chat_model = ChatOllama(**self.config.to_llm_kwargs())
        return self._chat_model
    
    def get_embeddings(self) -> Embeddings:
        """Get embeddings model for RAG."""
        if self._embeddings is None:
            from langchain_ollama import OllamaEmbeddings
            self._embeddings = OllamaEmbeddings(
                base_url=self.config.base_url,
                model="nomic-embed-text",
            )
        return self._embeddings
    
    async def list_models(self) -> list[str]:
        """List available models from Ollama server."""
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.config.base_url}/api/tags")
            response.raise_for_status()
            data = response.json()
            return [m["name"] for m in data.get("models", [])]
    
    async def pull_model(self, model: str) -> bool:
        """Pull a model from Ollama registry."""
        import httpx
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{self.config.base_url}/api/pull",
                json={"name": model, "stream": False}
            )
            return response.status_code == 200
    
    def with_config(self, **kwargs) -> "OllamaClient":
        """Create a new client with updated config."""
        new_config = OllamaConfig(
            base_url=kwargs.get("base_url", self.config.base_url),
            model=kwargs.get("model", self.config.model),
            temperature=kwargs.get("temperature", self.config.temperature),
            num_ctx=kwargs.get("num_ctx", self.config.num_ctx),
        )
        return OllamaClient(new_config)


# Lazy default client - only created when accessed
_default_client = None

def get_default_client() -> OllamaClient:
    global _default_client
    if _default_client is None:
        _default_client = OllamaClient()
    return _default_client

# Backward compatibility - function that returns the singleton
default_client = get_default_client
