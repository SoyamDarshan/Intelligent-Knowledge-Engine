"""Rules that keep the backend's layers apart, as plain functions over a source tree.

They take a directory instead of reading the real project, so each rule can be tested against
a small made-up tree (see test_boundary_rules_selftest.py) as well as the real one
(test_boundaries.py). Standard library only.
"""

import ast
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

MAX_FILE_LINES = 700
MAX_DIR_FILES = 10

# Files outside app/core/settings that still read the environment directly. Each one must
# have a reason, and the test fails once an entry stops being needed so it cannot rot.
ENV_ALLOWLIST: Mapping[str, str] = {
    "services/llm_providers/shared/__init__.py": (
        "reports which providers have an API key by reading os.environ; "
        "move it onto settings.llm and update tests/test_factory.py"
    ),
}

_ENV_NAMES = frozenset({"environ", "getenv", "putenv"})


@dataclass(frozen=True)
class Violation:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


@dataclass(frozen=True)
class ImportRule:
    """Limits on what the modules under ``scope`` (a path relative to the app root) import.

    ``allow`` lists the non-standard-library modules they may import (``None`` means no
    allow-list); ``file_allow`` adds more for single files. ``forbid`` lists modules they must
    not import. A name matches a module equal to it or beneath it; a trailing ``*`` matches
    any top-level name starting with the text before it.
    """

    scope: str
    allow: tuple[str, ...] | None = None
    forbid: tuple[str, ...] = ()
    file_allow: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


IMPORT_RULES: tuple[ImportRule, ...] = (
    ImportRule("core/settings", allow=("app.core.settings", "pydantic", "pydantic_settings")),
    ImportRule(
        "services/chunking",
        allow=("app.services.chunking",),
        file_allow={
            "services/chunking/registry.py": ("app.core.settings.chunking",),
            "services/chunking/recursive.py": ("langchain",),
        },
    ),
    ImportRule("services", forbid=("app.api",)),
    ImportRule("api", forbid=("qdrant_client", "litellm", "langchain*")),
)


def python_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)


def _matches(module: str, name: str) -> bool:
    if name.endswith("*"):
        return module.split(".")[0].startswith(name[:-1])
    return module == name or module.startswith(name + ".")


def imported_modules(path: Path) -> set[str]:
    """Absolute module names imported anywhere in the file, including inside functions."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module)
    return found


def oversized_files(root: Path, max_lines: int = MAX_FILE_LINES) -> list[Violation]:
    out = []
    for path in python_files(root):
        lines = len(path.read_text(encoding="utf-8").splitlines())
        if lines > max_lines:
            out.append(Violation(path.relative_to(root).as_posix(), f"{lines} lines > {max_lines}"))
    return out


def crowded_directories(root: Path, max_files: int = MAX_DIR_FILES) -> list[Violation]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        count = sum(1 for f in filenames if f.endswith(".py") and f != "__init__.py")
        if count > max_files:
            rel = Path(dirpath).relative_to(root).as_posix()
            out.append(Violation(rel, f"{count} python files > {max_files}"))
    return out


def import_violations(app_root: Path, rule: ImportRule) -> list[Violation]:
    out = []
    for path in python_files(app_root / rule.scope):
        rel = path.relative_to(app_root).as_posix()
        extra = rule.file_allow.get(rel, ())
        for module in sorted(imported_modules(path)):
            if any(_matches(module, name) for name in rule.forbid):
                out.append(Violation(rel, f"imports {module}, which {rule.scope} must not use"))
            elif rule.allow is not None and not _allowed(module, rule.allow + extra):
                out.append(Violation(rel, f"imports {module}, not allowed in {rule.scope}"))
    return out


def _allowed(module: str, allowed: Iterable[str]) -> bool:
    return module.split(".")[0] in sys.stdlib_module_names or any(
        _matches(module, name) for name in allowed
    )


def _is_os_environment_attribute(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr in _ENV_NAMES
        and isinstance(node.value, ast.Name)
        and node.value.id == "os"
    )


def _is_environment_import(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and node.module == "os"
        and node.level == 0
        and any(alias.name in _ENV_NAMES for alias in node.names)
    )


def reads_environment(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(_is_os_environment_attribute(n) or _is_environment_import(n) for n in ast.walk(tree))


def environment_violations(
    app_root: Path, allowlist: Mapping[str, str] = ENV_ALLOWLIST
) -> list[Violation]:
    out = []
    for path in python_files(app_root):
        rel = path.relative_to(app_root).as_posix()
        if rel.startswith("core/settings/") or rel in allowlist:
            continue
        if reads_environment(path):
            out.append(Violation(rel, "reads the environment; use app.core.settings instead"))
    return out


def stale_allowlist_entries(
    app_root: Path, allowlist: Mapping[str, str] = ENV_ALLOWLIST
) -> Sequence[str]:
    """Allow-listed files that no longer read the environment (or no longer exist)."""
    return [
        rel
        for rel in allowlist
        if not (app_root / rel).is_file() or not reads_environment(app_root / rel)
    ]
