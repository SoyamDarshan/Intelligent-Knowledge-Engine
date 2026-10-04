
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.embeddings import Embeddings
from app.core.config import settings

from .config import GeminiConfig, DEFAULT_MODEL


class GeminiClient:
    """Google Gemini client wrapper with extended functionality."""
    
    def __init__(self, config: GeminiConfig = None):
        self.config = config or GeminiConfig()
        self._chat_model = None
        self._embeddings = None
    
    @property
    def chat_model(self) -> ChatGoogleGenerativeAI:
        if self._chat_model is None:
            self._chat_model = ChatGoogleGenerativeAI(**self.config.to_llm_kwargs())
        return self._chat_model
    
    def get_embeddings(self, model: str = "text-embedding-004") -> Embeddings:
        """Get embeddings model for RAG."""
        if self._embeddings is None:
            self._embeddings = GoogleGenerativeAIEmbeddings(
                google_api_key=self.config.api_key,
                model=model,
            )
        return self._embeddings
    
    async def list_models(self) -> list[str]:
        """List available models from Google AI API."""
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={self.config.api_key}"
            )
            response.raise_for_status()
            data = response.json()
            return [m["name"].replace("models/", "") for m in data.get("models", [])]
    
    def with_config(self, **kwargs) -> "GeminiClient":
        """Create a new client with updated config."""
        new_config = GeminiConfig(
            api_key=kwargs.get("api_key", self.config.api_key),
            model=kwargs.get("model", self.config.model),
            temperature=kwargs.get("temperature", self.config.temperature),
            max_tokens=kwargs.get("max_tokens", self.config.max_tokens),
        )
        return GeminiClient(new_config)


default_client = GeminiClient()