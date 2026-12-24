"""Commands on explanations: ``check-quotes``. JSON on stdout, messages on stderr.

Exit codes: 0 no problem, 1 problems found, 2 the command was wrong or the file cannot be
read, 3 the book store cannot be used.
"""

import argparse
import io
import json
import os
import sqlite3
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from app.core.settings import settings
from app.services.bookstore.catalog import Catalog
from app.services.explanations.quotes import Report, check_quotes

OK, PROBLEMS, USAGE, UNAVAILABLE = 0, 1, 2, 3


def _fail(code: int, message: str) -> int:
    sys.stderr.write(f"error: {message}\n")
    return code


def _report(text: str, database: Path) -> Report | None:
    """None when no books are loaded; the store is never created here."""
    if not os.path.isfile(database):
        return None
    catalog = Catalog(database)
    try:
        return check_quotes(text, catalog) if catalog.books() else None
    finally:
        catalog.close()


def _check_quotes(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="ike check-quotes", description="Check the quotes in the footnotes of an explanation"
    )
    parser.add_argument("file", help="the explanation, a UTF-8 Markdown file")
    name = parser.parse_args(argv).file
    try:
        text = Path(name).read_text(encoding="utf-8-sig")
        full_path = str(Path(name).resolve())
    except (OSError, ValueError):
        return _fail(USAGE, f"cannot read {name}")
    try:
        report = _report(text, settings.books.data_dir / "books.db")
    except sqlite3.Error as error:
        return _fail(UNAVAILABLE, f"book store unavailable: {error}")
    if report is None:
        return _fail(UNAVAILABLE, "no books are loaded; run ingest first")
    output = {"file": full_path, **asdict(report)}
    sys.stdout.write(json.dumps(output, ensure_ascii=False, indent=1) + "\n")
    return PROBLEMS if report.problems else OK


COMMANDS: dict[str, Callable[[list[str]], int]] = {"check-quotes": _check_quotes}


def main(argv: list[str]) -> int:
    """Run the command named by the first argument, one of ``COMMANDS``."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # Windows would otherwise use its ANSI code page
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    return COMMANDS[argv[0]](argv[1:])
