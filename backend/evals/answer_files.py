"""The files a run keeps under BOOKS_DATA_DIR: the records, the score table and the sheet."""

import json
from pathlib import Path
from typing import Any


def read_records(path: Path) -> list[dict[str, Any]]:
    """The records written so far. A line cut off by a stopped run is skipped."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def append_record(path: Path, record: dict[str, Any]) -> None:
    cut_off = path.exists() and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(("\n" if cut_off else "") + json.dumps(record) + "\n")


def write_report(folder: Path, scores: str, sheet: str) -> Path:
    """Write the table and the review sheet; return where the sheet is."""
    (folder / "report.txt").write_text(scores + "\n", encoding="utf-8")
    return _keep(folder, sheet + "\n")


def _keep(folder: Path, sheet: str) -> Path:
    """Write the sheet without overwriting one that differs: marks may be typed into it."""
    path, number = folder / "review.md", 1
    while path.exists() and path.read_text(encoding="utf-8") != sheet:
        number += 1
        path = folder / f"review-{number}.md"
    path.write_text(sheet, encoding="utf-8")
    return path
