"""Shared test fixtures for LLM provider tests."""

import os
from dataclasses import dataclass, field
from typing import Any

import pytest


@dataclass
class ProviderConfig:
    """Simple provider configuration for tests."""

    model: str = ""
    temperature: float = 0.7
    base_url: str | None = None
    extra_params: dict[str, Any] = field(default_factory=dict)


@pytest.fixture
def mock_ollama_config():
    """Mock Ollama configuration."""
    return ProviderConfig(
        base_url="http://localhost:11434",
        model="llama3.2:3b",
        temperature=0.7,
        extra_params={"num_ctx": 8192},
    )


@pytest.fixture
def mock_openai_config():
    """Mock OpenAI configuration."""
    return ProviderConfig(
        model="gpt-4o-mini",
        temperature=0.7,
        extra_params={"api_key": "test-openai-key"},
    )


@pytest.fixture
def mock_anthropic_config():
    """Mock Anthropic configuration."""
    return ProviderConfig(
        model="claude-3-5-sonnet-20241022",
        temperature=0.7,
        extra_params={"api_key": "test-anthropic-key"},
    )


@pytest.fixture
def mock_gemini_config():
    """Mock Gemini configuration."""
    return ProviderConfig(
        model="gemini-1.5-flash",
        temperature=0.7,
        extra_params={"api_key": "test-gemini-key"},
    )


@pytest.fixture
def mock_provider_config():
    """Generic provider config fixture."""
    return ProviderConfig(model="test-model", temperature=0.5)


@pytest.fixture
def temp_env_vars():
    """Temporarily set environment variables for testing."""
    original_env = dict(os.environ)
    os.environ["OPENAI_API_KEY"] = "test-openai-key"
    os.environ["ANTHROPIC_API_KEY"] = "test-anthropic-key"
    os.environ["GEMINI_API_KEY"] = "test-gemini-key"
    yield
    os.environ.clear()
    os.environ.update(original_env)


@pytest.fixture
def sample_documents():
    """Sample document data for testing."""
    return [
        {"content": "Test document 1", "source": "doc1.txt", "page": 1},
        {"content": "Test document 2", "source": "doc2.pdf", "page": 5},
    ]
