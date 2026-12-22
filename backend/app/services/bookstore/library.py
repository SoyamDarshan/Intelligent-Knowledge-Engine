"""The book store as the web app uses it: search for chat, and uploads loaded as jobs.

The chat app and the command line share one store (``BOOKS_*``), so a file uploaded in the
browser and one loaded with ``ike.py ingest`` are read, cut and embedded the same way.
"""

import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path, PureWindowsPath
from typing import Any

from app.core.settings import settings
from app.core.settings.books import BooksSettings
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.extract import SUFFIXES
from app.services.bookstore.index import BookIndex
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import Passage, Searcher
from app.services.bookstore.vectors import VectorIndex


@dataclass
class Job:
    id: str
    filename: str
    status: str = "queued"  # queued, loading, done, failed
    report: dict[str, Any] | None = None  # the ingest report, as ``ike.py ingest`` prints it
    error: str | None = None


def safe_name(filename: str) -> str:
    """The file name alone, without any folder part a client sent; refused if not loadable."""
    name = PureWindowsPath(filename).name  # splits on both / and \
    suffix = Path(name).suffix.lower()
    if suffix not in SUFFIXES or name.lower() == suffix:
        raise ValueError(f"only {', '.join(SUFFIXES)} files can be loaded, not {filename!r}")
    return name


class Library:
    """Searches open their own catalog connection; uploads load one at a time, in order."""

    def __init__(
        self,
        data_dir: Path,
        index: BookIndex,
        piece_chars: int,
        section_chars: int,
        result_chars: int,
    ) -> None:
        self._data_dir = data_dir
        self._index = index
        self._piece_chars = piece_chars
        self._section_chars = section_chars
        self._result_chars = result_chars
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._loader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="book-upload")
        self._pending: list[Future[None]] = []

    @classmethod
    def from_settings(cls, config: BooksSettings) -> "Library":
        return cls(
            config.data_dir,
            VectorIndex(config),
            config.piece_chars,
            config.section_chars,
            config.result_chars,
        )

    def _catalog(self) -> Catalog:
        return Catalog(self._data_dir / "books.db")

    def search(self, query: str, limit: int = 5) -> list[Passage]:
        """As ``ike.py search``; raises StoreUnavailable when nothing can be searched."""
        catalog = self._catalog()
        try:
            searcher = Searcher(catalog, self._index, self._section_chars, self._result_chars)
            return searcher.search(query, limit)
        finally:
            catalog.close()

    def upload(self, filename: str, content: bytes) -> str:
        """Save the file in the store's uploads folder and queue it for loading."""
        folder = self._data_dir / "uploads"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / safe_name(filename)
        path.write_bytes(content)
        job = Job(uuid.uuid4().hex, path.name)
        with self._lock:
            self._jobs[job.id] = job
            self._pending.append(self._loader.submit(self._load, job, path))
        return job.id

    def job(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _load(self, job: Job, path: Path) -> None:
        job.status = "loading"
        catalog = self._catalog()
        try:
            report = Ingestor(catalog, self._index, self._piece_chars).run([path])
            job.report = asdict(report)
            job.status = "failed" if report.failed else "done"
            if report.failed:
                job.error = report.failed[0]["error"]
        except Exception as error:  # the job carries the reason; the server keeps running
            job.error = f"{type(error).__name__}: {error}"
            job.status = "failed"
        finally:
            catalog.close()

    def join(self) -> None:
        """Wait until every queued upload has finished (for tests and shutdown)."""
        with self._lock:
            pending = list(self._pending)
        wait(pending)

    def close(self) -> None:
        self._loader.shutdown(wait=True)


@cache
def shared_library() -> Library:
    """The one library the web app uses, built from the ``BOOKS_*`` settings on first use."""
    return Library.from_settings(settings.books)


def context_prompt(question: str, passages: list[Passage]) -> str:
    """The question with numbered book passages, so the answer can cite them as [n]."""
    if not passages:
        return question
    blocks = []
    for number, found in enumerate(passages, start=1):
        pages = (
            f"PDF page {found.page}"
            if found.page == found.page_end
            else f"PDF pages {found.page}-{found.page_end}"
        )
        # Some names already carry the year, as in "... 2nd Edition (2026)".
        year = f" ({found.year})" if found.year and str(found.year) not in found.book else ""
        blocks.append(f"[{number}] {found.book}{year}, {pages}:\n{found.text}")
    return (
        "Passages from the user's books:\n\n"
        + "\n\n".join(blocks)
        + "\n\nAnswer from these passages and cite each claim with its number, like [1]. "
        "If they do not answer the question, say so before adding anything else.\n\n"
        f"Question: {question}"
    )


def sources(passages: list[Passage]) -> list[dict[str, Any]]:
    """What the chat client shows under an answer; ``n`` matches the [n] in the prompt."""
    return [
        {
            "n": number,
            "book": found.book,
            "year": found.year,
            "page": found.page,
            "page_end": found.page_end,
            "figure_page": found.figure_page,
        }
        for number, found in enumerate(passages, start=1)
    ]
