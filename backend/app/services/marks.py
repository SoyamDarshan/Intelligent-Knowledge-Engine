"""The owner's right / partly / wrong marks on answers, one JSON line each.

They hold book text, so they live in the books data folder, never in the repository.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def save_mark(data_dir: Path, mark: dict[str, Any]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    line = {"at": datetime.now(timezone.utc).isoformat(), **mark}
    with (data_dir / "marks.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(line, ensure_ascii=False) + "\n")
