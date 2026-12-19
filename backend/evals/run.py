"""Run the retrieval eval on the loaded store. From backend/: ``python -m evals.run``.

``--save`` replaces the baseline for that mode. The store, model and sizes come from the
BOOKS_* settings, so another model is evaluated by pointing them at a second store.
"""

import argparse  # noqa: I001 baseline
import json
import sys
from dataclasses import asdict
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore import vectors
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.search import Searcher
from evals.score import evaluate, worse

HERE = Path(__file__).parent


def _config(catalog: Catalog) -> dict[str, object]:
    """What could explain a difference between two runs."""
    config = settings.books
    document, query = vectors._FORMATS.get(config.embedding_model.split(":")[0], vectors._PLAIN)
    books = catalog.books()
    return {
        "model": config.embedding_model,
        "document_format": document,
        "query_format": query,
        "piece_chars": config.piece_chars,
        "section_chars": config.section_chars,
        "min_similarity": config.min_similarity,
        "books": len(books),
        "passages": sum(book.passages for book in books),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("hybrid", "vector"), default="hybrid")
    parser.add_argument("--save", action="store_true", help="make this run the baseline")
    args = parser.parse_args()
    config = settings.books
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    catalog = Catalog(config.data_dir / "books.db")
    searcher = Searcher(
        catalog, vectors.VectorIndex(config), config.section_chars, config.result_chars
    )
    run = evaluate(
        questions,
        lambda q: [asdict(p) for p in searcher.search(q, limit=10, mode=args.mode)],
    )
    run = {"config": _config(catalog), **run}
    catalog.close()

    path = HERE / f"baseline-{args.mode}.json"
    base = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    out = sys.stdout.write
    for key, value in run["config"].items():
        if base and base["config"].get(key) != value:
            out(f"changed  {key}: {base['config'].get(key)!r} -> {value!r}\n")
    for name, value in run["metrics"].items():
        old = base["metrics"].get(name) if base else None
        out(f"{name:28} {value:.3f}" + (f"  ({value - old:+.3f})\n" if old is not None else "\n"))
    if base:
        for question in worse(base["outcomes"], run["outcomes"]):
            before, after = base["outcomes"][question], run["outcomes"][question]
            out(f"worse    {before} -> {after}  {question}\n")
    if args.save:
        text = json.dumps(run, indent=1, ensure_ascii=False) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        out(f"saved {path.name}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
