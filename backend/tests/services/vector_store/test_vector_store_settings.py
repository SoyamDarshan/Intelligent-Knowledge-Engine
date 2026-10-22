"""The vector store takes its connection, embedding and search values from settings."""

from types import SimpleNamespace

import pytest

from app.core.settings import Settings
from app.services import knowledge_service as knowledge_module
from app.services import vector_store as vector_store_module

ENV_NAMES = [
    "QDRANT_HOST",
    "QDRANT_PORT",
    "QDRANT_COLLECTION",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSION",
    "RETRIEVAL_LIMIT",
    "RETRIEVAL_SCORE_THRESHOLD",
    "OLLAMA_BASE_URL",
]


class FakeQdrantClient:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.existing = []
        self.created = []
        self.searches = []

    def get_collections(self):
        return SimpleNamespace(collections=[SimpleNamespace(name=n) for n in self.existing])

    def create_collection(self, collection_name, vectors_config):
        self.created.append((collection_name, vectors_config))

    def search(self, collection_name, query_vector, limit, score_threshold):
        self.searches.append(
            {"collection": collection_name, "limit": limit, "score_threshold": score_threshold}
        )
        return []


class FakeEmbeddings:
    def __init__(self, base_url, model):
        self.base_url = base_url
        self.model = model

    def embed_query(self, text):
        return [0.0]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def build_service(monkeypatch):
    """Create a VectorStoreService from the current environment, with fake clients."""

    def build():
        monkeypatch.setattr(vector_store_module, "settings", Settings())
        monkeypatch.setattr(vector_store_module, "QdrantClient", FakeQdrantClient)
        monkeypatch.setattr(vector_store_module, "OllamaEmbeddings", FakeEmbeddings)
        return vector_store_module.VectorStoreService()

    return build


class TestConnectionAndEmbeddings:
    def test_defaults_match_the_previous_hard_coded_values(self, build_service):
        service = build_service()

        assert (service.client.host, service.client.port) == ("qdrant", 6333)
        assert service.embeddings.base_url == "http://ollama:11434"
        assert service.embeddings.model == "nomic-embed-text"

    def test_environment_values_are_used(self, monkeypatch, build_service):
        monkeypatch.setenv("QDRANT_HOST", "db")
        monkeypatch.setenv("QDRANT_PORT", "7000")
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://emb:1")
        monkeypatch.setenv("EMBEDDING_MODEL", "other-model")

        service = build_service()

        assert (service.client.host, service.client.port) == ("db", 7000)
        assert service.embeddings.base_url == "http://emb:1"
        assert service.embeddings.model == "other-model"


class TestCollectionCreation:
    def test_missing_collection_is_created_with_default_size_and_cosine(self, build_service):
        service = build_service()

        service.ensure_collection()

        ((name, params),) = service.client.created
        assert name == "documents"
        assert params.size == 768
        assert params.distance.value == "Cosine"

    def test_environment_sets_collection_name_and_vector_size(self, monkeypatch, build_service):
        monkeypatch.setenv("QDRANT_COLLECTION", "kb")
        monkeypatch.setenv("EMBEDDING_DIMENSION", "384")
        service = build_service()

        service.ensure_collection()

        ((name, params),) = service.client.created
        assert (name, params.size) == ("kb", 384)

    def test_an_explicit_collection_name_wins(self, build_service):
        service = build_service()

        service.ensure_collection("custom")

        assert service.client.created[0][0] == "custom"

    def test_existing_collection_is_left_alone(self, build_service):
        service = build_service()
        service.client.existing = ["documents"]

        service.ensure_collection()

        assert service.client.created == []


class TestSearchDefaults:
    @pytest.mark.asyncio
    async def test_limit_and_threshold_default_to_five_and_half(self, build_service):
        service = build_service()

        await service.search("question")

        assert service.client.searches == [
            {"collection": "documents", "limit": 5, "score_threshold": 0.5}
        ]

    @pytest.mark.asyncio
    async def test_environment_changes_limit_and_threshold(self, monkeypatch, build_service):
        monkeypatch.setenv("RETRIEVAL_LIMIT", "2")
        monkeypatch.setenv("RETRIEVAL_SCORE_THRESHOLD", "0.8")
        service = build_service()

        await service.search("question")

        search = service.client.searches[0]
        assert (search["limit"], search["score_threshold"]) == (2, 0.8)

    @pytest.mark.asyncio
    async def test_explicit_arguments_win_and_zero_threshold_is_honoured(self, build_service):
        service = build_service()

        await service.search("question", limit=1, score_threshold=0.0)

        search = service.client.searches[0]
        assert (search["limit"], search["score_threshold"]) == (1, 0.0)


class TestKnowledgeServiceSearch:
    @pytest.mark.asyncio
    async def test_it_passes_no_limit_or_collection_so_the_settings_apply(self, monkeypatch):
        calls = []

        class FakeStore:
            async def search(self, query, **kwargs):
                calls.append(kwargs)
                return []

        monkeypatch.setattr(knowledge_module, "vector_store", FakeStore())

        await knowledge_module.knowledge_service.search("question")

        assert calls == [{"collection": None, "limit": None, "score_threshold": None}]
