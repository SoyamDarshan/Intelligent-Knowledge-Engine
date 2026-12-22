# managed by boilerplate sha256=e47896859c6243b4f7f776a5a39fb84b6ceb1355c99be2f0fcbd10a55c7c0505
from __future__ import annotations

import re
import subprocess
import sys


# --- boilerplate.guards.suppressions ---
"""The no-new-suppressions pre-commit hook (spec 1.5).

Fails on any staged added line that holds a lint or type suppression unless the
line also says `baseline` or `reason:`. Stdlib only: `render` bundles it into
`.boilerplate/hooks/no_new_suppressions.py` in the target repo.
"""


TOKENS = (
    "noqa",
    "eslint-disable",
    "#[allow(",
    "#![allow(",
    "type: ignore",
    "@ts-ignore",
)
MARKS = ("baseline", "reason:")
MESSAGE = (
    "new suppression without a reason: restructure the code instead, "
    'or add "reason: <why>" for a genuine exception'
)
IGNORED_PREFIX = ".boilerplate/"
_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _bad(text: str) -> bool:
    return any(t in text for t in TOKENS) and not any(m in text for m in MARKS)


def _path(header: str) -> str | None:
    """The new path from a `+++ b/<path>` line; None for a deleted file."""
    target = header[4:].strip().strip('"')
    return target[2:] if target.startswith("b/") else None


def violations(diff: str) -> list[str]:
    """`<path>:<line>: MESSAGE` for each added line with an unreasoned suppression."""
    found: list[str] = []
    path: str | None = None
    line = old_left = new_left = 0
    for raw in diff.replace("\r\n", "\n").split("\n"):
        if old_left or new_left:  # inside a hunk: every line is content
            if raw.startswith("+"):
                if path and not path.startswith(IGNORED_PREFIX) and _bad(raw[1:]):
                    found.append(f"{path}:{line}: {MESSAGE}")
                line, new_left = line + 1, new_left - 1
            elif raw.startswith("-"):
                old_left -= 1
            elif raw.startswith(" "):
                line, old_left, new_left = line + 1, old_left - 1, new_left - 1
            continue
        if raw.startswith("+++ "):
            path = _path(raw)
        elif m := _HUNK.match(raw):
            old_left = int(m.group(1) or 1)
            line = int(m.group(2))
            new_left = int(m.group(3) or 1)
    return found


def main(argv: list[str]) -> int:
    """Check the staged diff; 1 when any added line breaks the rule."""
    del argv  # pre-commit passes no filenames (pass_filenames: false)
    diff = subprocess.run(
        # Fixed prefixes: diff.noprefix / diff.mnemonicPrefix would change `b/`.
        [
            "git",
            "diff",
            "--cached",
            "-U0",
            "--no-color",
            "--no-ext-diff",
            "--src-prefix=a/",
            "--dst-prefix=b/",
        ],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8", errors="replace")
    found = violations(diff)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
