"""``ingest``, ``search``, ``books``, ``remove``, ``update``, ``figures`` and ``page-image``. JSON on stdout, everything else on stderr.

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
from app.services.bookstore.figures.describe import DEFAULT_MODEL, OllamaDescriber
from app.services.bookstore.figures.pages import page_png
from app.services.bookstore.figures.prompts import CURRENT, PROMPTS
from app.services.bookstore.figures.run import FigureLoader, Redo
from app.services.bookstore.ingest import Ingestor, find_book
from app.services.bookstore.search import MAX_LIMIT, Passage, Searcher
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


def _pages(value: str) -> tuple[int, ...]:
    found: set[int] = set()
    try:
        for part in value.split(","):
            first, _, last = part.partition("-")
            found.update(range(int(first), int(last or first) + 1))
    except ValueError as error:
        raise argparse.ArgumentTypeError("use numbers like 5,7,9-12") from error
    return tuple(sorted(found))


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
    figures = commands.add_parser("figures", help="describe figure pages so search finds them")
    figures.add_argument("--book", help="only this book: its name or full path")
    figures.add_argument("--model", default=DEFAULT_MODEL, help="Ollama vision model")
    figures.add_argument(
        "--prompt", choices=sorted(PROMPTS), default=CURRENT, help="prompt version"
    )
    figures.add_argument("--redo-pages", type=_pages, default=(), help="PDF pages, e.g. 5,7,9-12")
    figures.add_argument("--redo-old-prompt", action="store_true", help="made with an older prompt")
    figures.add_argument("--redo-no-figure", action="store_true", help="pages judged no figure")
    figures.add_argument("--backfill-only", action="store_true", help="only write legacy records")
    figure = commands.add_parser(
        "figure", help="the figure record of one page: text, picture, label"
    )
    figure.add_argument(
        "--book", required=True, help="its name from the books command, or its path"
    )
    figure.add_argument("--page", required=True, type=int, help="PDF page, counted from 1")
    image = commands.add_parser("page-image", help="save a page of a PDF as a picture")
    image.add_argument("book", help="its name from the books command, or its full path")
    image.add_argument("page", type=int, help="PDF page, counted from 1")
    return root


def _page_image(catalog: Catalog, name: str, number: int) -> dict[str, object]:
    book = find_book(catalog, name)
    path = Path(book.path)
    if path.suffix.lower() != ".pdf":
        raise BookNotFound(f"{book.name} is not a PDF")
    if not path.is_file():
        raise FileNotFoundError(f"the book's file is gone: {path}")
    try:
        png = page_png(path, number, dpi=150)
    except ValueError as error:
        raise BookNotFound(str(error)) from error
    folder = settings.books.data_dir / "pages"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{book.id}-{number}.png"
    target.write_bytes(png)
    return {"book": book.name, "page": number, "image": str(target.resolve())}


def _figure(catalog: Catalog, name: str, number: int) -> dict[str, object]:
    book = find_book(catalog, name)
    found = catalog.figures.view(book.name, book.id, number, catalog.data_dir)
    if found is None:
        have = catalog.figures.pages(book.id)
        shown = ", ".join(map(str, have[:30])) + (" ..." if len(have) > 30 else "")
        raise BookNotFound(
            f"no figure record for page {number} of {book.name}; "
            + (f"pages with records: {shown}" if have else "this book has no figure records yet")
        )
    return found


def _hit(passage: Passage) -> dict[str, object]:
    """A search hit as JSON; the ``figure`` key is there only for a figure with a record."""
    item = asdict(passage)
    if item["figure"] is None:
        del item["figure"]
    return item


def _dropped(lost: dict[str, int]) -> dict[str, object]:
    """Only when a replaced book had figure records, so the usual output stays as it was."""
    return {"figure_records_dropped": lost} if lost else {}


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
        if args.command == "figure":
            return OK, _figure(catalog, args.book, args.page)
        if args.command == "page-image":
            return OK, _page_image(catalog, args.book, args.page)
        if args.command == "figures" and args.redo_pages and not args.book:
            raise BookNotFound("--redo-pages needs --book")
        if args.command == "figures" and args.backfill_only:
            return OK, {"backfilled": catalog.figures.backfill()}
        index = VectorIndex(config)
        if args.command == "search":
            searcher = Searcher(catalog, index, config.section_chars, config.result_chars)
            found = searcher.search(args.topic, args.limit, args.book, args.around, args.mode)
            return OK, [_hit(passage) for passage in found]
        if args.command == "figures":
            only = [find_book(catalog, args.book)] if args.book else None
            describer = OllamaDescriber(config.ollama_url, args.model, args.prompt)
            redo = Redo(args.redo_pages, args.redo_old_prompt, args.redo_no_figure)
            done = FigureLoader(catalog, index, describer, _progress).run(only, redo)
            return (FILES_FAILED if done.failed else OK), asdict(done)
        ingestor = Ingestor(catalog, index, config.piece_chars, _progress)
        if args.command == "remove":
            gone = ingestor.remove(args.book)
            return OK, {"removed": gone.name, "passages_removed": gone.passages}
        if args.command == "update":
            report, removed = ingestor.update(args.book, args.file)
            output = {
                **asdict(report),
                "removed": removed,
                **_dropped(ingestor.figure_records_dropped),
            }
            return (OK if removed else FILES_FAILED), output
        report = ingestor.run(args.folders)
        return (FILES_FAILED if report.failed else OK), {
            **asdict(report),
            **_dropped(ingestor.figure_records_dropped),
        }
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
