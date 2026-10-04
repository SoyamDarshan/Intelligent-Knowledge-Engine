"""Anthropic provider implementation."""
import os
from typing import AsyncGenerator
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from app.services.llm_providers.shared.provider_base import LLMProvider, ProviderConfig
from app.services.llm_providers.shared.capabilities import ANTHROPIC_CAPABILITIES, ProviderCapabilities


class AnthropicProvider(LLMProvider):
    """Anthropic LLM provider."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        api_key = config.extra_params.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("Anthropic API key not configured")
        kwargs = config.to_llm_kwargs()
        kwargs["api_key"] = api_key
        self.llm = ChatAnthropic(**kwargs)
    
    async def chat_stream(self, prompt: str, history: list) -> AsyncGenerator[str, None]:
        messages = [SystemMessage(content="You are a helpful AI assistant.")]
        for msg in history:
            if msg.get("role") == "user":
                messages.append(HumanMessage(content=msg.get("content")))
        messages.append(HumanMessage(content=prompt))
        
        async for chunk in self.llm.astream(messages):
            yield chunk.content
    
    def get_capabilities(self) -> ProviderCapabilities:
        return ANTHROPIC_CAPABILITIES
