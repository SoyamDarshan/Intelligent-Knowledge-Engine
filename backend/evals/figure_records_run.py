"""Build version 4 figure records for the 29 test pages; touch neither books.db nor Qdrant.

Pictures go below ``--data`` (outside the repository), and so does the result: the output holds
the book's own words and must never be committed. Run it under the GPU lock:

    node <gpu-lock> run --name "ike figure records" --need-mb 6500 -- ^
      uv run python -m evals.figure_records_run --data C:/Users/user/.ike-animation/figure-eval
"""

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore.extract import Book, read_book
from app.services.bookstore.figures.build import Source, build_dossier
from app.services.bookstore.figures.describe import DEFAULT_MODEL, OllamaDescriber
from app.services.bookstore.figures.label import NOTE

HERE = Path(__file__).parent
BOOKS = Path("E:/Learning Guide/animation_books")


def record(entry: dict[str, object], books: dict[str, Book], describer: OllamaDescriber,
           data: Path) -> dict[str, object]:  # fmt: skip
    name, page = str(entry["book"]), int(str(entry["page"]))
    path = BOOKS / f"{name}.pdf"
    started = time.monotonic()
    if name not in books:
        books[name] = read_book(path)
    dossier = build_dossier(describer, Source(path, books[name], data, f"{len(books)}"), page)
    label = dossier.label
    return {
        "id": entry["id"], "book": name, "pdf_page": page, "printed_page": dossier.printed_page,
        "status": label.status, "reason": label.reason,
        "label": {"pictures": label.count, "kind": label.kinds, "number": label.number,
                  "printed": label.printed, "note": NOTE},
        "flags": list(dossier.pointing.flags),
        "pointing_text": [asdict(piece) for piece in dossier.pointing.pieces],
        "page_image": dossier.images.page.path if dossier.images else None,
        "crops": [asdict(crop) for crop in dossier.images.crops] if dossier.images else [],
        "crop_note": dossier.images.note if dossier.images else None,
        "search_text": dossier.search_text(),
        "seconds": round(time.monotonic() - started, 1),
    }  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--data", type=Path, required=True, help="where pictures and the result go")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    pages = json.loads((HERE / "figure_pages.json").read_text(encoding="utf-8"))["pages"]
    describer = OllamaDescriber(settings.books.ollama_url, args.model, "v4")
    books: dict[str, Book] = {}
    results = []
    for entry in pages:
        results.append(record(entry, books, describer, args.data))
        sys.stderr.write(f"{entry['id']}: {results[-1]['status']} {results[-1]['seconds']} s\n")
    args.data.mkdir(parents=True, exist_ok=True)
    (args.data / "records.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
