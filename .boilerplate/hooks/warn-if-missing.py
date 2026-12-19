# managed by boilerplate sha256=ed9af32b333594682d42ddfd0e616005a0d1e4d24d82a4f8920893e66becb4eb
"""Run a hook command; handle a missing tool the same way on Windows and Linux.

Usage: warn-if-missing.py [--require] [--hint TEXT] [--cd FOLDER]
           [--skip-unless-file NAME[,NAME...] --skip-message TEXT]
           [--semgrepignore]
           TOOL -- COMMAND [ARGS...]

--cd: run COMMAND in FOLDER (relative to the repo root), the module folder of a
repo whose code sits in a subfolder such as backend/.

--skip-unless-file: when no file with any of these names exists in the tree
(.git, node_modules, target and virtualenvs are not searched), print the
--skip-message on stdout and exit 0 before anything else, locally and in CI.

--semgrepignore: COMMAND ends with `--files`, after which pre-commit appends the
file names. Semgrep scans every file named to it, even an ignored one, so the
names that `.semgrepignore` covers are removed first (git reads the file, and
any nested one, as gitignore rules). Without a `.semgrepignore` in the root,
semgrep's own default list is used. When no name is left, COMMAND is not run.

TOOL missing (or TOOL is docker and the daemon is not running):
  - default: print a visible WARNING on stderr and exit 0 (hook skipped)
  - --require, or BOILERPLATE_CI=1 in the environment: print an ERROR with the
    install hint on stderr and exit 1
TOOL present: run COMMAND and exit with its exit code.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

SKIP_DIRS = {".git", "node_modules", "target", ".venv", "venv", "__pycache__"}
USAGE = (
    "usage: warn-if-missing.py [--require] [--hint TEXT] [--cd FOLDER] "
    "[--skip-unless-file NAMES --skip-message TEXT] [--semgrepignore] "
    "TOOL -- COMMAND..."
)
IGNORE_FILE = ".semgrepignore"
FILES_MARKER = "--files"
# What semgrep ignores when a project has no .semgrepignore.
DEFAULT_IGNORES = (
    "build/",
    "vendor/",
    "dist/",
    "*.min.js",
    ".env/",
    ".tox/",
    "node_modules/",
    ".npm/",
    ".yarn/",
    ".venv/",
    "_opam/",
    "_build/",
    "_cargo/",
    "test/",
    "tests/",
    "testsuite/",
    "*_test.go",
)


def _has_any_file(names: set[str]) -> bool:
    for _root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if names.intersection(files):
            return True
    return False


def _take_option(head: list[str], flag: str) -> str | None:
    """Remove `flag VALUE` from `head` and return VALUE ('' if it has none)."""
    if flag not in head:
        return None
    i = head.index(flag)
    value = head[i + 1] if i + 1 < len(head) else ""
    del head[i : i + 2]
    return value


def _missing(tool: str) -> str | None:
    if shutil.which(tool) is None:
        return f"{tool} is not installed"
    if tool == "docker":
        probe = subprocess.run(["docker", "info"], capture_output=True, check=False)
        if probe.returncode != 0:
            return "docker is installed but the daemon is not running"
    return None


def _drop_ignored(files: list[str]) -> list[str]:
    """`files` without the tracked ones that the .semgrepignore rules cover."""
    rules = [f"--exclude-per-directory={IGNORE_FILE}"]
    if not os.path.exists(IGNORE_FILE):
        rules += [f"--exclude={pattern}" for pattern in DEFAULT_IGNORES]
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--ignored", *rules],
        capture_output=True,
        check=True,
    ).stdout
    ignored = set(listed.decode("utf-8", "surrogateescape").split("\0"))
    return [f for f in files if f not in ignored]


def main(argv: list[str]) -> int:
    if "--" not in argv:
        print(USAGE, file=sys.stderr)
        return 2
    split = argv.index("--")
    head, command = argv[:split], argv[split + 1 :]
    require = "--require" in head
    scoped = "--semgrepignore" in head
    head = [a for a in head if a not in ("--require", "--semgrepignore")]
    hint = _take_option(head, "--hint") or ""
    folder = _take_option(head, "--cd")
    only_files = _take_option(head, "--skip-unless-file")
    skip_message = _take_option(head, "--skip-message") or ""
    if len(head) != 1 or not command:
        print(USAGE, file=sys.stderr)
        return 2
    if only_files is not None:
        wanted = {n for n in only_files.split(",") if n}
        if not _has_any_file(wanted):
            print(skip_message or f"no {only_files} found, nothing to check")
            return 0
    files: list[str] = []
    if scoped:
        if FILES_MARKER not in command:
            print(USAGE, file=sys.stderr)
            return 2
        at = command.index(FILES_MARKER)
        command, files = command[:at], _drop_ignored(command[at + 1 :])
        if not files:
            print(f"every file is ignored by {IGNORE_FILE} rules; nothing to scan")
            return 0
    tool = head[0]
    problem = _missing(tool)
    if problem is None:
        command = [a.replace("{cwd}", os.getcwd()) for a in command]
        command[0] = shutil.which(command[0]) or command[0]  # finds .cmd shims
        cwd = folder or None
        return subprocess.run(command + files, check=False, cwd=cwd).returncode
    suffix = f" Install: {hint}" if hint else ""
    if require or os.environ.get("BOILERPLATE_CI") == "1":
        print(f"ERROR: {problem}; this hook cannot run.{suffix}", file=sys.stderr)
        return 1
    print(f"WARNING: {problem}; SKIPPING this check.{suffix}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
