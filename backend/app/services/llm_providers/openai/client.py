
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.embeddings import Embeddings
from app.core.config import settings

from .config import OpenAIConfig, DEFAULT_MODEL


class OpenAIClient:
    """OpenAI client wrapper with extended functionality."""
    
    def __init__(self, config: OpenAIConfig = None):
        self.config = config or OpenAIConfig()
        self._chat_model = None
        self._embeddings = None
    
    @property
    def chat_model(self) -> ChatOpenAI:
        if self._chat_model is None:
            self._chat_model = ChatOpenAI(**self.config.to_llm_kwargs())
        return self._chat_model
    
    def get_embeddings(self, model: str = "text-embedding-3-small") -> Embeddings:
        """Get embeddings model for RAG."""
        if self._embeddings is None:
            self._embeddings = OpenAIEmbeddings(
                api_key=self.config.api_key,
                model=model,
            )
        return self._embeddings
    
    async def list_models(self) -> list[str]:
        """List available models from OpenAI API."""
        import httpx
        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        async with httpx.AsyncClient() as client:
            response = await client.get("https://api.openai.com/v1/models", headers=headers)
            response.raise_for_status()
            data = response.json()
            return [m["id"] for m in data.get("data", [])]
    
    def with_config(self, **kwargs) -> "OpenAIClient":
        """Create a new client with updated config."""
        new_config = OpenAIConfig(
            api_key=kwargs.get("api_key", self.config.api_key),
            base_url=kwargs.get("base_url", self.config.base_url),
            model=kwargs.get("model", self.config.model),
            temperature=kwargs.get("temperature", self.config.temperature),
            max_tokens=kwargs.get("max_tokens", self.config.max_tokens),
        )
        return OpenAIClient(new_config)


default_client = OpenAIClient()