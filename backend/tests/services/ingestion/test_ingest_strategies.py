"""Ingestion with the configurable chunker: strategies, re-ingestion and failures."""

import pytest
from langchain_core.documents import Document as LoaderDocument

from app.services import ingestion as ingestion_module
from app.services.ingestion import ingest_documents, ingestion_service

GUIDE = (
    "# Guide\n\nWelcome to the guide. It has two sentences.\n\n"
    "## Install\n\nRun the installer. Then restart the shell.\n"
)


async def upload(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return await ingestion_service.process_file_path(str(path), name)


class TestStrategiesThroughIngestion:
    @pytest.mark.asyncio
    async def test_section_strategy_stores_headings_and_section_ids(
        self, store, configure, tmp_path
    ):
        configure(CHUNKING_STRATEGY="section")

        count = await upload(tmp_path, "guide.md", GUIDE)

        assert count == 2
        assert [
            (s["meta"]["section_id"], s["meta"]["heading"], s["meta"]["chunk_index"], s["text"])
            for s in store.stored
        ] == [
            ("guide.md:p0:s1", "Guide", 0, "Welcome to the guide. It has two sentences."),
            ("guide.md:p0:s2", "Guide > Install", 0, "Run the installer. Then restart the shell."),
        ]

    @pytest.mark.asyncio
    async def test_fixed_strategy_uses_the_configured_size(self, store, configure, tmp_path):
        configure(CHUNKING_STRATEGY="fixed", CHUNKING_MAX_CHARS="10", CHUNKING_OVERLAP_CHARS="0")

        count = await upload(tmp_path, "n.txt", "a" * 25)

        assert count == 3
        assert [len(s["text"]) for s in store.stored] == [10, 10, 5]

    @pytest.mark.asyncio
    async def test_the_return_value_is_the_number_of_chunks_stored(self, store, tmp_path):
        count = await upload(tmp_path, "n.txt", "short")

        assert count == len(store.stored) == 1

    @pytest.mark.asyncio
    async def test_ingest_documents_follows_the_same_strategy(self, store, configure):
        configure(CHUNKING_STRATEGY="section")

        await ingest_documents([{"content": GUIDE, "source": "guide.md"}])

        assert [s["meta"]["heading"] for s in store.stored] == ["Guide", "Guide > Install"]

    @pytest.mark.asyncio
    async def test_the_collection_reaches_both_the_store_and_the_prune(self, store):
        await ingest_documents([{"content": "text", "source": "a"}], collection="notes")

        assert store.stored[0]["collection"] == "notes"
        assert store.prunes[0]["collection"] == "notes"


class TestIds:
    @pytest.mark.asyncio
    async def test_ids_are_unique_within_a_run_and_repeat_across_runs(
        self, store, configure, tmp_path
    ):
        configure(CHUNKING_STRATEGY="section")

        await upload(tmp_path, "guide.md", GUIDE)
        first = [s["id"] for s in store.stored]
        await upload(tmp_path, "guide.md", GUIDE)
        second = [s["id"] for s in store.stored[len(first) :]]

        assert len(set(first)) == len(first) == 2
        assert first == second
        assert all(len(i) == 32 for i in first)


class TestReingestion:
    @pytest.mark.asyncio
    async def test_uploading_the_same_file_twice_keeps_one_copy(self, store, tmp_path):
        await upload(tmp_path, "n.txt", "same text")
        await upload(tmp_path, "n.txt", "same text")

        assert store.texts_of("n.txt") == ["same text"]

    @pytest.mark.asyncio
    async def test_a_shorter_new_version_removes_the_old_chunks(self, store, configure, tmp_path):
        configure(CHUNKING_STRATEGY="section")
        await upload(tmp_path, "guide.md", GUIDE)

        await upload(tmp_path, "guide.md", "# Guide\n\nWelcome to the guide.\n")

        assert store.texts_of("guide.md") == ["Welcome to the guide."]

    @pytest.mark.asyncio
    async def test_switching_strategy_replaces_the_previous_chunks(
        self, store, configure, tmp_path
    ):
        configure(CHUNKING_STRATEGY="section")
        await upload(tmp_path, "guide.md", GUIDE)
        configure(CHUNKING_STRATEGY="fixed", CHUNKING_MAX_CHARS="30", CHUNKING_OVERLAP_CHARS="0")

        await upload(tmp_path, "guide.md", GUIDE)

        assert all(":s" in p["meta"]["section_id"] for p in store.points.values())
        assert {p["meta"]["section_id"] for p in store.points.values()} == {"guide.md:p0:s0"}
        assert "".join(store.texts_of("guide.md")) != ""
        assert len(store.points) > 2

    @pytest.mark.asyncio
    async def test_other_sources_are_left_alone(self, store, tmp_path):
        await upload(tmp_path, "a.txt", "alpha")
        await upload(tmp_path, "b.txt", "beta")

        await upload(tmp_path, "a.txt", "alpha changed")

        assert store.texts_of("b.txt") == ["beta"]
        assert store.texts_of("a.txt") == ["alpha changed"]

    @pytest.mark.asyncio
    async def test_an_emptied_file_clears_its_chunks(self, store, tmp_path):
        await upload(tmp_path, "a.txt", "alpha")

        count = await upload(tmp_path, "a.txt", "")

        assert count == 0
        assert store.texts_of("a.txt") == []

    @pytest.mark.asyncio
    async def test_pages_of_one_source_are_all_kept(self, store):
        await ingest_documents(
            [
                {"content": "page one text", "source": "book.pdf", "page": 0},
                {"content": "page two text", "source": "book.pdf", "page": 1},
            ]
        )

        assert store.texts_of("book.pdf") == ["page one text", "page two text"]
        assert len(store.prunes) == 1 and len(store.prunes[0]["keep"]) == 2

    @pytest.mark.asyncio
    async def test_a_pdf_re_upload_keeps_every_page(self, store, monkeypatch):
        class FakePdfLoader:
            def __init__(self, file_path):
                pass

            def load(self):
                return [
                    LoaderDocument(page_content="page A", metadata={"page": 0}),
                    LoaderDocument(page_content="page B", metadata={"page": 1}),
                ]

        monkeypatch.setattr(ingestion_module, "PyPDFLoader", FakePdfLoader)

        await ingestion_service.process_file_path("x.pdf", "x.pdf")
        await ingestion_service.process_file_path("x.pdf", "x.pdf")

        assert store.texts_of("x.pdf") == ["page A", "page B"]


class TestFailures:
    @pytest.mark.asyncio
    async def test_a_failed_load_leaves_the_existing_chunks_in_place(self, store, tmp_path):
        await upload(tmp_path, "a.txt", "alpha")

        count = await ingestion_service.process_file_path(str(tmp_path / "gone.txt"), "a.txt")

        assert count == 0
        assert store.texts_of("a.txt") == ["alpha"]
        assert len(store.prunes) == 1  # only the first, successful upload pruned

    @pytest.mark.asyncio
    async def test_a_failure_while_storing_leaves_a_mix_never_an_empty_source(
        self, store, configure, tmp_path
    ):
        configure(CHUNKING_STRATEGY="fixed", CHUNKING_MAX_CHARS="5", CHUNKING_OVERLAP_CHARS="0")
        await upload(tmp_path, "a.txt", "aaaaabbbbb")
        store.fail_on_store = len(store.stored) + 2  # the second chunk of the next upload

        count = await upload(tmp_path, "a.txt", "cccccddddd")

        assert count == 0
        assert store.texts_of("a.txt") == ["bbbbb", "ccccc"]  # new first chunk, old second chunk
        assert len(store.prunes) == 1  # nothing was pruned by the failed run

    @pytest.mark.asyncio
    async def test_running_the_ingestion_again_after_a_failure_repairs_the_source(
        self, store, configure, tmp_path
    ):
        configure(CHUNKING_STRATEGY="fixed", CHUNKING_MAX_CHARS="5", CHUNKING_OVERLAP_CHARS="0")
        await upload(tmp_path, "a.txt", "aaaaabbbbb")
        store.fail_on_store = len(store.stored) + 2
        await upload(tmp_path, "a.txt", "cccccddddd")
        store.fail_on_store = None

        count = await upload(tmp_path, "a.txt", "cccccddddd")

        assert count == 2
        assert store.texts_of("a.txt") == ["ccccc", "ddddd"]

    @pytest.mark.asyncio
    async def test_nothing_is_pruned_when_a_document_list_fails_to_store(self, store):
        store.fail_on_store = 1

        with pytest.raises(RuntimeError):
            await ingest_documents([{"content": "text", "source": "a"}])

        assert store.prunes == []
