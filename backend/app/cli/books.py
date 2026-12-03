"""``ingest``, ``search``, ``books``, ``remove`` and ``update``. JSON on stdout, everything else on stderr.

Exit codes: 0 done (an empty list is a result), 1 some files failed to load,
2 the command was wrong, 3 the store cannot be used. See docs/book-store.md.
"""

import argparse
import io
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.errors import BookNotFound, StoreUnavailable
from app.services.bookstore.ingest import Ingestor
from app.services.bookstore.search import MAX_LIMIT, Searcher
from app.services.bookstore.vectors import VectorIndex

OK, FILES_FAILED, USAGE, UNAVAILABLE = 0, 1, 2, 3


def _limit(value: str) -> int:
    number = int(value)
    if not 1 <= number <= MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"must be 1 to {MAX_LIMIT}")
    return number


def _count(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return number


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="ike", description="Local book store")
    commands = root.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="load every PDF and text file below folders")
    ingest.add_argument("folders", nargs="+", type=Path)
    search = commands.add_parser("search", help="passages about a topic")
    search.add_argument("topic")
    search.add_argument("--limit", type=_limit, default=5)
    search.add_argument("--book", help="only books whose name contains this")
    search.add_argument("--around", type=_count, default=0)
    search.add_argument("--mode", choices=("hybrid", "vector"), default="hybrid")
    commands.add_parser("books", help="list loaded books")
    remove = commands.add_parser("remove", help="take a book out of the store")
    remove.add_argument("book", help="its name from the books command, or its full path")
    update = commands.add_parser("update", help="replace a book with another file")
    update.add_argument("book", help="the book to replace")
    update.add_argument("file", type=Path)
    return root


def _progress(line: str) -> None:
    sys.stderr.write(line + "\n")
    sys.stderr.flush()


def _run(args: argparse.Namespace) -> tuple[int, object]:
    config = settings.books
    catalog = Catalog(config.data_dir / "books.db")
    try:
        if args.command == "books":
            return OK, [
                {"book": b.name, "year": b.year, "pages": b.pages, "passages": b.passages}
                for b in catalog.books()
            ]
        index = VectorIndex(config)
        if args.command == "search":
            searcher = Searcher(catalog, index, config.section_chars, config.result_chars)
            found = searcher.search(args.topic, args.limit, args.book, args.around, args.mode)
            return OK, [asdict(passage) for passage in found]
        ingestor = Ingestor(catalog, index, config.piece_chars, _progress)
        if args.command == "remove":
            gone = ingestor.remove(args.book)
            return OK, {"removed": gone.name, "passages_removed": gone.passages}
        if args.command == "update":
            report, removed = ingestor.update(args.book, args.file)
            return (OK if removed else FILES_FAILED), {**asdict(report), "removed": removed}
        report = ingestor.run(args.folders)
        return (FILES_FAILED if report.failed else OK), asdict(report)
    finally:
        catalog.close()


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # Windows would otherwise use its ANSI code page
            stream.reconfigure(encoding="utf-8")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        code, output = _run(args)
    except (FileNotFoundError, BookNotFound) as error:
        sys.stderr.write(f"error: {error}\n")
        return USAGE
    except StoreUnavailable as error:
        sys.stderr.write(f"book store unavailable: {error}\n")
        return UNAVAILABLE
    except Exception as error:  # callers rely on the exit code, not a traceback
        sys.stderr.write(f"book store unavailable: {type(error).__name__}: {error}\n")
        return UNAVAILABLE
    sys.stdout.write(json.dumps(output, ensure_ascii=False, indent=1) + "\n")
    return code
