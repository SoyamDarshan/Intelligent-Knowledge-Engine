# managed by boilerplate sha256=e0b15a622d4595328b548e0907d011e24de47fed862799b8e28a9a40ff1747e0
# --- boilerplate.size.count ---
"""Count code lines: lines that are neither blank nor comment-only (spec 1.1).

Stdlib only: this module is bundled into the target repo's size-check hook.
"""

from __future__ import annotations

from typing import Literal

Lang = Literal["python", "js", "rust"]

_EXTENSIONS: dict[str, Lang] = {
    ".py": "python",
    ".ts": "js",
    ".tsx": "js",
    ".js": "js",
    ".jsx": "js",
    ".mjs": "js",
    ".cjs": "js",
    ".rs": "rust",
}


def lang_of(path: str) -> Lang | None:
    """The language a source path is counted as, or None (also for `.d.ts`)."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    if name.endswith(".d.ts"):
        return None
    dot = name.rfind(".")
    return _EXTENSIONS.get(name[dot:]) if dot > 0 else None


def _strip_leading_blocks(s: str, in_block: bool) -> tuple[str, bool]:
    """Drop block comments at the start of a stripped line; return the rest."""
    while True:
        if in_block:
            end = s.find("*/")
            if end < 0:
                return "", True
            s, in_block = s[end + 2 :].lstrip(), False
        elif s.startswith("/*"):
            s, in_block = s[2:], True
        else:
            return s, False


def count_code_lines(text: str, lang: Lang) -> int:
    """Lines with code. A string line that looks like a comment counts as one.

    Python: `#` lines are comments; docstrings are code. JS/TS and Rust: `//`
    lines and lines inside `/* ... */` are comments. A block comment is only
    tracked when it opens at the start of a line; one opened after code (often
    a glob in a string) is ignored, so such a file is over- not under-counted.
    """
    count = 0
    in_block = False
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if lang == "python":
            count += bool(s) and not s.startswith("#")
            continue
        s, in_block = _strip_leading_blocks(s, in_block)
        count += bool(s) and not s.startswith("//")
    return count


# --- boilerplate.size.scope ---
"""Which files the size check reads, and reading them safely.

Stdlib only: this module is bundled into the target repo's size-check hook.
"""


import fnmatch
import subprocess
from pathlib import Path


SKIP_PARTS: frozenset[str] = frozenset(
    {
        "node_modules",
        "target",
        ".venv",
        ".git",
        "dist",
        "build",
        "generated",
        ".boilerplate",
    }
)


def _excluded(path: str, exclude: tuple[str, ...]) -> bool:
    for glob in exclude:
        # fnmatch's `*` already crosses `/`; `**/` also matches zero folders.
        if fnmatch.fnmatchcase(path, glob):
            return True
        if glob.startswith("**/") and fnmatch.fnmatchcase(path, glob[3:]):
            return True
    return False


def in_scope(path: str, enabled: set[Lang], exclude: tuple[str, ...]) -> bool:
    """A source file of an enabled language, outside skipped folders and excludes."""
    posix = path.replace("\\", "/")
    if lang_of(posix) not in enabled:
        return False
    if any(part in SKIP_PARTS for part in posix.split("/")[:-1]):
        return False
    return not _excluded(posix, exclude)


def read_text(root: Path, path: str) -> str | None:
    """The file's text, or None when it is missing or not UTF-8."""
    try:
        return (root / path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def tracked_files(root: Path) -> list[str]:
    """Paths git tracks under root, as POSIX paths relative to root."""
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


# --- boilerplate.size.mods ---
"""Find Claude mods (plugin folders written in TypeScript) in a repo.

Stdlib only: this module is bundled into the target repo's size-check hook.
"""


import os
from pathlib import Path


MAX_DEPTH = 2
HOOKS_JSON = "hooks/hooks.json"
TSCONFIG = "tsconfig.json"


def _has_typescript(folder: Path) -> bool:
    """A `.ts` or `.tsx` file below folder, not looking inside skipped folders."""
    for _dir, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_PARTS]
        if any(f.endswith((".ts", ".tsx")) and not f.endswith(".d.ts") for f in files):
            return True
    return False


def _candidates(root: Path) -> list[str]:
    """Folders at depth 1 or 2 outside skipped folders, as POSIX paths, sorted."""
    found: list[str] = []
    for dirpath, dirs, _files in os.walk(root):
        rel = Path(dirpath).relative_to(root).parts
        dirs[:] = [d for d in dirs if d not in SKIP_PARTS]
        if len(rel) >= MAX_DEPTH:
            dirs[:] = []
        if rel:
            found.append("/".join(rel))
    return sorted(found)


def find_mod_roots(root: Path) -> list[str]:
    """Mod roots: depth 1 or 2 folders with hooks/hooks.json and a .ts/.tsx file."""
    return [
        mod
        for mod in _candidates(root)
        if (root / mod / HOOKS_JSON).is_file() and _has_typescript(root / mod)
    ]


def nearest_tsconfig(root: Path, mod: str) -> str | None:
    """`<mod>/tsconfig.json`, else the first tsconfig.json found walking up to root."""
    folder = Path(mod)
    while True:
        candidate = folder / TSCONFIG
        if (root / candidate).is_file():
            return candidate.as_posix()
        if folder == Path("."):
            return None
        folder = folder.parent


# --- boilerplate.size.names ---
"""The grab-bag name rule (spec 1.2): no `utils`, `helpers`, `misc` or `common`.

Stdlib only: this module is bundled into the target repo's size-check hook.
"""


BANNED_STEMS = ("utils", "helpers", "misc", "common")
NAME_MESSAGE = (
    "name the module after its one job (e.g. dates.py, paths.ts); "
    "grab-bag modules are not allowed"
)


def banned_name(path: str) -> bool:
    """True when the file name before its first dot is a banned stem."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return name.split(".", 1)[0] in BANNED_STEMS


# --- boilerplate.size.baseline ---
"""The size baseline: which files may stay over the limit, and the checks.

Stdlib only: this module is bundled into the target repo's size-check hook.
"""


import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


BASELINE_PATH = ".boilerplate/size-baseline.json"
_INVALID = (
    f"FAIL size: {BASELINE_PATH} is not valid JSON; "
    "restore it from git or rerun bootstrap --remeasure-size"
)
_SPLIT = (
    "Split it by responsibility into deep modules; "
    "do not delete comments or blank lines to fit."
)
_MOVED = (
    " (a moved file loses its baseline entry: split it, "
    "or run bootstrap --remeasure-size)"
)


@dataclass
class Baseline:
    files: dict[str, int]
    allowed_names: list[str]


class BaselineError(Exception):
    """The baseline file is unreadable; the message is one FAIL line."""


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _parse(data: Any) -> Baseline:
    if not isinstance(data, dict):
        raise BaselineError(_INVALID)
    files = data.get("files", {})
    names = data.get("allowed_names", [])
    ok_files = isinstance(files, dict) and all(_is_count(v) for v in files.values())
    ok_names = isinstance(names, list) and all(isinstance(n, str) for n in names)
    if not (ok_files and ok_names):
        raise BaselineError(_INVALID)
    return Baseline(dict(files), list(names))


def load(root: Path) -> Baseline:
    """The committed baseline; an empty one when the file does not exist."""
    path = root / BASELINE_PATH
    if not path.exists():
        return Baseline({}, [])
    try:
        return _parse(json.loads(path.read_bytes().decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaselineError(_INVALID) from exc


def dump(b: Baseline) -> str:
    data = {"allowed_names": sorted(b.allowed_names), "files": b.files}
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def _lines(root: Path, path: str) -> int | None:
    """Code lines of a readable source file, else None (missing, not UTF-8)."""
    lang = lang_of(path)
    text = read_text(root, path) if lang is not None else None
    if lang is None or text is None:
        return None
    return count_code_lines(text, lang)


def _name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _size_failure(path: str, n: int, b: Baseline, max_lines: int) -> str | None:
    allowed = b.files.get(path)
    if allowed is not None and allowed > max_lines:
        if n <= allowed:
            return None
        return (
            f"FAIL size: {path} grew from {allowed} to {n} code lines "
            f"(baseline {allowed}). A file over the limit may not grow."
        )
    if n <= max_lines:
        return None
    msg = f"FAIL size: {path} has {n} code lines (limit {max_lines}). {_SPLIT}"
    if allowed is None and any(_name(k) == _name(path) and k != path for k in b.files):
        msg += _MOVED
    return msg


def check(root: Path, paths: list[str], b: Baseline, max_lines: int) -> list[str]:
    """FAIL lines for the given paths (callers pass only in-scope paths)."""
    fails: list[str] = []
    for path in paths:
        n = _lines(root, path)
        if n is None:
            continue
        size = _size_failure(path, n, b, max_lines)
        if size:
            fails.append(size)
        if banned_name(path) and path not in b.allowed_names:
            fails.append(f"FAIL name: {path}: {NAME_MESSAGE}")
    return fails


def measure(root: Path, paths: list[str], max_lines: int) -> Baseline:
    """A fresh baseline: files over the limit and existing grab-bag names."""
    files: dict[str, int] = {}
    names: list[str] = []
    for path in paths:
        n = _lines(root, path)
        if n is None:
            continue
        if n > max_lines:
            files[path] = n
        if banned_name(path):
            names.append(path)
    return Baseline(files, sorted(names))


def tighten(root: Path, b: Baseline, max_lines: int) -> Baseline:
    """Lower shrunk entries; drop entries at or under the limit or deleted.

    Never raises an entry. A file that exists but is not UTF-8 keeps its entry.
    """
    files: dict[str, int] = {}
    for path, allowed in b.files.items():
        if not (root / path).is_file():
            continue
        n = _lines(root, path)
        if n is None:
            files[path] = allowed
        elif n > max_lines:
            files[path] = min(n, allowed)
    names = [p for p in b.allowed_names if (root / p).is_file()]
    return Baseline(files, names)


# --- boilerplate.size.hook ---
"""The size-check pre-commit hook: file size, grab-bag names, baseline tightening.

Stdlib only: `render` bundles this package into one script in the target repo,
which does not have the boilerplate installed. Run it as
`python .boilerplate/hooks/size_check.py <files>`.
"""


import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any


CONFIG = "boilerplate.toml"
DEFAULT_MAX_LINES = 250
_LANGS: dict[str, Lang] = {"python": "python", "node": "js", "rust": "rust"}
TIGHTENED = f"size baseline tightened; stage {BASELINE_PATH} and commit again"
NEEDS_311 = (
    "FAIL size: the size-check hook needs Python 3.11 or newer to read "
    f"{CONFIG}; reinstall pre-commit with Python 3.11+ (for example "
    "`uv tool install --python 3.12 pre-commit`)"
)
LOOSE = (
    "size baseline is loose: run the size-check hook locally and commit the baseline"
)


class _ConfigError(Exception):
    pass


def _size_settings(raw: dict[str, Any]) -> tuple[int, tuple[str, ...]]:
    size = raw.get("size", {})
    if not isinstance(size, dict):
        raise _ConfigError(f"FAIL size: {CONFIG} [size] must be a table")
    max_lines = size.get("max_lines", DEFAULT_MAX_LINES)
    if (
        not isinstance(max_lines, int)
        or isinstance(max_lines, bool)
        or not 100 <= max_lines <= 1000
    ):
        raise _ConfigError(
            f"FAIL size: {CONFIG} size.max_lines must be a whole number "
            "from 100 to 1000"
        )
    exclude = size.get("exclude", [])
    if not isinstance(exclude, list) or not all(isinstance(g, str) for g in exclude):
        raise _ConfigError(
            f"FAIL size: {CONFIG} size.exclude must be a list of strings"
        )
    return max_lines, tuple(exclude)


def _settings(root: Path) -> tuple[int, tuple[str, ...], set[Lang]]:
    """max_lines, exclude and enabled languages; every language without a config."""
    path = root / CONFIG
    if not path.exists():
        return DEFAULT_MAX_LINES, (), set(_LANGS.values())
    try:
        # Imported here: pre-commit may run on Python 3.9/3.10, which lack it.
        import tomllib
    except ImportError as exc:
        raise _ConfigError(NEEDS_311) from exc
    try:
        raw = tomllib.loads(path.read_bytes().decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise _ConfigError(f"FAIL size: {CONFIG} is not valid TOML") from exc
    langs = raw.get("languages", {})
    if not isinstance(langs, dict):
        raise _ConfigError(f"FAIL size: {CONFIG} [languages] must be a table")
    enabled: set[Lang] = {
        _LANGS[k] for k, on in langs.items() if k in _LANGS and on is True
    }
    max_lines, exclude = _size_settings(raw)
    if find_mod_roots(root):
        enabled.add("js")  # a Claude mod's TypeScript is checked without `node`
    return max_lines, exclude, enabled


def main(
    argv: list[str],
    root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Check the given files; tighten the baseline. 1 on any failure or rewrite."""
    root = root or Path.cwd()
    env = os.environ if env is None else env
    try:
        max_lines, exclude, enabled = _settings(root)
        baseline = load(root)
    except (_ConfigError, BaselineError) as exc:
        print(exc)
        return 1
    paths = [p.replace("\\", "/") for p in argv]
    paths = [p for p in paths if in_scope(p, enabled, exclude)]
    fails = check(root, paths, baseline, max_lines)
    for line in fails:
        print(line)
    tightened = tighten(root, baseline, max_lines)
    if dump(tightened) == dump(baseline):
        return 1 if fails else 0
    if env.get("BOILERPLATE_CI"):
        print(LOOSE)
        return 1
    with (root / BASELINE_PATH).open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(dump(tightened))
    print(TIGHTENED)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
