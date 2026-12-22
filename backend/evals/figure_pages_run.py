"""Describe the 29 test pages of ``figure_pages.json`` with one prompt version; write nothing to a store.

Not part of the book store commands. It reads the book files and the stored descriptions
(``books.db`` opened read-only) and saves the new answers beside the stored one:

    node <gpu-lock> run --name "ike figure test" --need-mb 8000 -- ^
      uv run python -m evals.figure_pages_run --prompt v2 --render scan --out v2.json

``--prompt v1 --render full`` is today's behaviour (the baseline). ``--prompt v3`` also reads the
book's own text for each page (``figures/context.py``) and gives it to the model; the result
keeps the text given, where it came from and which prompt version really ran.
"""

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore.extract import Book, read_book
from app.services.bookstore.figures.answer import judge
from app.services.bookstore.figures.describe import DEFAULT_MODEL, OllamaDescriber
from app.services.bookstore.figures.pages import SEARCH_DPI, figure_png, page_png
from app.services.bookstore.figures.prompts import NEEDS_TEXT, PROMPTS
from app.services.bookstore.figures.records import FIGURE_BASE
from app.services.bookstore.figures.text.context import PageText, collect

HERE = Path(__file__).parent
BOOKS = Path("E:/Learning Guide/animation_books")
STORE = Path.home() / ".ike-animation" / "books.db"


def stored_description(db_path: Path, book: str, page: int) -> str | None:
    """What the store holds now for the page (None: judged no figure, or never looked at)."""
    db = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        row = db.execute(
            "SELECT p.text FROM pieces p JOIN books b ON b.id = p.book_id "
            "WHERE b.name = ? AND p.position = ?",
            (book, FIGURE_BASE - page),
        ).fetchone()
    finally:
        db.close()
    return str(row[0]) if row else None


def page_text(
    args: argparse.Namespace, books: dict[str, Book], entry: dict[str, object]
) -> PageText | None:
    """The book's text for the page, when the prompt version takes it (books are read once)."""
    if args.prompt not in NEEDS_TEXT:
        return None
    name = str(entry["book"])
    if name not in books:
        books[name] = read_book(args.books / f"{name}.pdf")
    return collect(books[name].pages, books[name].labels, int(str(entry["page"])))


def run(args: argparse.Namespace) -> list[dict[str, object]]:
    pages = json.loads((HERE / "figure_pages.json").read_text(encoding="utf-8"))["pages"]
    describer = OllamaDescriber(settings.books.ollama_url, args.model, args.prompt)
    render = figure_png if args.render == "scan" else page_png
    books: dict[str, Book] = {}
    results = []
    for entry in pages:
        started = time.monotonic()
        path = args.books / f"{entry['book']}.pdf"
        context = page_text(args, books, entry)
        answer = describer.describe(render(path, entry["page"], SEARCH_DPI), context)
        verdict = judge(answer)
        results.append(
            {
                "id": entry["id"],
                "book": entry["book"],
                "page": entry["page"],
                "role": entry["role"],
                "stored": stored_description(args.store, entry["book"], entry["page"]),
                "answer": answer,
                "status": verdict.status,
                "reason": verdict.reason,
                "prompt_used": describer.used_version,
                "given_text": context.text if context else None,
                "text_source": json.loads(context.source()) if context else None,
                "prompt_tokens": describer.last_prompt_tokens,
                "seconds": round(time.monotonic() - started, 1),
            }
        )
        sys.stderr.write(f"{entry['id']} {entry['book'][:30]} p{entry['page']}: {verdict.status}\n")
    return results


def markdown(results: list[dict[str, object]], title: str) -> str:
    lines = [f"# {title}", ""]
    for item in results:
        lines += [
            f"## {item['id']} {item['book']}, page {item['page']} ({item['status']})",
            "",
            f"**Stored today:** {item['stored'] or '(none: judged no figure)'}",
            "",
            f"**New answer:** {item['answer']}",
            "",
        ]
        if item.get("text_source"):
            source = item["text_source"]
            lines += [f"**Text given ({source}):**\n\n{item['given_text'] or '(none)'}", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--prompt", choices=sorted(PROMPTS), required=True)
    parser.add_argument("--render", choices=("full", "scan"), default="full")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", type=Path, required=True, help="the JSON file to write")
    parser.add_argument("--books", type=Path, default=BOOKS)
    parser.add_argument("--store", type=Path, default=STORE, help="books.db, opened read-only")
    args = parser.parse_args()
    results = run(args)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    args.out.with_suffix(".md").write_text(markdown(results, args.out.stem), encoding="utf-8")
    total = sum(float(str(r["seconds"])) for r in results)
    sys.stderr.write(f"{len(results)} pages, {total:.0f} s of model time\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
