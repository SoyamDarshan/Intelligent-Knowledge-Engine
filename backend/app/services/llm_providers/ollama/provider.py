"""Ollama provider implementation."""
from typing import AsyncGenerator
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from app.services.llm_providers.shared.provider_base import LLMProvider, ProviderConfig
from app.services.llm_providers.shared.capabilities import OLLAMA_CAPABILITIES, ProviderCapabilities


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.llm = ChatOllama(**config.to_llm_kwargs())
    
    async def chat_stream(self, prompt: str, history: list) -> AsyncGenerator[str, None]:
        messages = [SystemMessage(content="You are a helpful AI assistant empowered with RAG capabilities.")]
        for msg in history:
            if msg.get("role") == "user":
                messages.append(HumanMessage(content=msg.get("content")))
            # AI messages could be added if needed
        messages.append(HumanMessage(content=prompt))
        
        async for chunk in self.llm.astream(messages):
            yield chunk.content
    
    def get_capabilities(self) -> ProviderCapabilities:
        return OLLAMA_CAPABILITIES
