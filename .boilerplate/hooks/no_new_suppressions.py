# managed by boilerplate sha256=da3b2bd829ec4e3e1f704cf8e5053bc7725ae027ee0bce08ac4b40d541808ce9
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys


# --- boilerplate.guards.suppressions ---
"""The no-new-suppressions pre-commit hook (spec 1.5).

Fails on any added line that holds a lint or type suppression unless the line
also says `baseline` or `reason:`. It reads the staged diff, or with `--base REF`
what the branch added since it left REF. Stdlib only: `render` bundles it into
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


def _ref_exists(ref: str) -> bool:
    command = ["git", "rev-parse", "--verify", "--quiet", ref]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0


def _no_common_history(ref: str) -> bool:
    """True when `ref` and HEAD share no commit, as in a shallow clone."""
    command = ["git", "merge-base", ref, "HEAD"]
    # 1: no merge base; other failures are left to `git diff`, which reports them.
    return subprocess.run(command, capture_output=True, check=False).returncode == 1


def main(argv: list[str]) -> int:
    """Check a diff; 1 when any added line breaks the rule."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="check what HEAD added since it left this ref")
    base = parser.parse_args(argv).base
    if base is not None and not _ref_exists(base):
        print(f"{base} not found: suppressions not compared with it")
        return 1 if os.environ.get("BOILERPLATE_CI") else 0
    if base is not None and _no_common_history(base):
        print(f'no common history with {base}; run "git fetch --unshallow"')
        return 1
    diff = subprocess.run(
        # Fixed prefixes: diff.noprefix / diff.mnemonicPrefix would change `b/`.
        [
            "git",
            "diff",
            f"{base}...HEAD" if base else "--cached",
            "-U0",
            "--no-color",
            "--no-ext-diff",
            "--src-prefix=a/",
            "--dst-prefix=b/",
        ],
        stdout=subprocess.PIPE,  # stderr stays visible: git says why it failed
        check=True,
    ).stdout.decode("utf-8", errors="replace")
    found = violations(diff)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
