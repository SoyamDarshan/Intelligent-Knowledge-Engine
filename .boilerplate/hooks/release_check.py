# managed by boilerplate sha256=0ad503d180a102363bf6b08458b2b46deef9a8ff167027d686652e3bbdd5e411
from __future__ import annotations

import argparse
import collections.abc  # not `from`: the bundle would import from it twice
import contextlib
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


# --- boilerplate.release.settings ---
"""The `[release]` table of boilerplate.toml (stdlib only: it is bundled)."""


_RELEASE_KEYS = ("required", "script", "command")
_RELEASE_ALLOWED = {
    "required": "true, false (or leave it out while undecided)",
    "script": "a path inside the repo, forward slashes, no control characters",
    "command": "a command from the repo root, forward slashes, no control characters",
}
_DRIVE_PREFIX = re.compile(r"[A-Za-z]:")


class ReleaseError(Exception):
    """A `[release]` value that is missing or not allowed."""


@dataclass(frozen=True)
class Release:
    required: bool | None = None  # None: nobody has decided yet
    script: str = ""
    command: str = ""


def parse_release(raw: dict[str, Any]) -> Release:
    """The `[release]` table of the whole TOML document `raw`."""
    table = raw.get("release", {})
    if not isinstance(table, dict):
        raise ReleaseError(
            f"[release] must be a table; allowed keys: {', '.join(_RELEASE_KEYS)}"
        )
    for key in table:
        if key not in _RELEASE_KEYS:
            raise ReleaseError(
                f"[release] has an unknown key {key!r}; "
                f"allowed: {', '.join(_RELEASE_KEYS)}"
            )
    required = table.get("required")
    if "required" in table and not isinstance(required, bool):
        raise _release_refusal("required", required)
    script = _release_text(table, "script")
    command = _release_text(table, "command")
    if required:  # otherwise a push must get through, whatever these hold
        _require_release_value("script", script, _is_release_script_path)
        _require_release_value("command", command, _is_release_command)
    return Release(required, script, command)


def _require_release_value(
    key: str, value: str, allowed: Callable[[str], bool]
) -> None:
    if not value:
        raise ReleaseError(
            f"release.{key} is missing and release.required = true needs it; "
            f"allowed: {_RELEASE_ALLOWED[key]}"
        )
    if not allowed(value):
        raise _release_refusal(key, value)


def _release_refusal(key: str, value: object) -> ReleaseError:
    return ReleaseError(
        f"release.{key} = {value!r} is not allowed; allowed: {_RELEASE_ALLOWED[key]}"
    )


def _release_text(table: dict[str, Any], key: str) -> str:
    value = table.get(key, "")
    if not isinstance(value, str) or any(
        unicodedata.category(char) == "Cc" for char in value
    ):
        raise _release_refusal(key, value)
    return value


def _is_release_script_path(script: str) -> bool:
    return not (
        not script.strip()
        or "\\" in script
        or script.startswith("/")
        or script.split("/")[-1] in ("", ".")  # a folder, not a file
        or _DRIVE_PREFIX.match(script)
        or ".." in script.split("/")
    )


def _is_release_command(command: str) -> bool:
    """True when it splits, as in a shell, into a program and its arguments."""
    if "\\" in command:  # forward slashes only
        return False
    try:
        words = shlex.split(command)
    except ValueError:  # an open quote
        return False
    return bool(words and words[0])


# --- boilerplate.release.workspace ---
"""A throwaway clone of one commit, and an environment free of the hook's own."""


_NO_PUSH_URL = "no-push://release-check"
_SERVER_PREFIXES = ("https://", "http://", "ssh://", "git@", "git://", "file://")


class GitError(Exception):
    """A git command failed; the message is git's own."""


def clean_env() -> dict[str, str]:
    """This environment without git's hook variables and the hook's Python."""
    listed = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],
        capture_output=True,
        text=True,
        check=True,
    )
    # PWD and OLDPWD name the user's folder.
    dropped = {*listed.stdout.split(), "VIRTUAL_ENV", "PWD", "OLDPWD"}
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in dropped and not name.startswith("PRE_COMMIT")
    }
    hook_env = os.environ.get("VIRTUAL_ENV")
    if hook_env:
        own = {_same_path(os.path.join(hook_env, name)) for name in ("Scripts", "bin")}
        env["PATH"] = os.pathsep.join(
            folder
            for folder in env.get("PATH", "").split(os.pathsep)
            if _same_path(folder) not in own
        )
    return env


def _same_path(folder: str) -> str:
    return os.path.normcase(os.path.normpath(folder))


def run_git(folder: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args],
        cwd=folder,
        env=clean_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode:
        raise GitError(f"git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


@contextlib.contextmanager
def temporary_clone(
    root: Path, commit: str, branch: str
) -> collections.abc.Iterator[Path]:
    """`commit` of the repo at `root`, checked out as `branch` in a temp folder."""
    root = root.resolve()
    temp = Path(tempfile.mkdtemp(prefix="release-check-"))
    try:
        clone = temp / root.name
        # --shared copies no objects, so deleting the clone cannot touch the repo's.
        options = (
            *("--quiet", "--shared", "--no-checkout"),
            *("--origin", "origin"),  # whatever clone.defaultRemoteName says
            *("-c", "core.longpaths=true"),
        )
        run_git(temp, "clone", *options, str(root), str(clone))
        _set_origin(root, clone)
        run_git(clone, "checkout", "--quiet", "-B", branch, commit)
        yield clone
    finally:
        _delete_folder(temp)


def _set_origin(root: Path, clone: Path) -> None:
    """The repo's own `origin`, for reading only."""
    if "origin" not in run_git(root, "remote").split():
        run_git(clone, "remote", "remove", "origin")
        return
    url = run_git(root, "remote", "get-url", "origin").strip()
    if (root / url).exists():  # a folder, perhaps relative to the repo
        url = str((root / url).resolve())
    run_git(clone, "remote", "set-url", "origin", url)
    run_git(clone, "remote", "set-url", "--push", "origin", _NO_PUSH_URL)


def release_env(clone: Path) -> dict[str, str]:
    """The script's environment: clean, and pushing by URL fails in every repo.

    Git reads GIT_CONFIG_* in each repo the script touches, its own clones too.
    """
    prefixes: list[str] = list(_SERVER_PREFIXES)
    if "origin" in run_git(clone, "remote").split():
        url = run_git(clone, "remote", "get-url", "origin").strip()
        # Without `.git` it covers both spellings, and beats a user's shorter rule.
        short = url.removesuffix(".git")
        prefixes.append(short)
        if os.path.isdir(url):  # a script may spell a folder either way
            prefixes += [short.replace("\\", "/"), short.replace("/", "\\")]
    env = clean_env()
    prefixes = list(dict.fromkeys(prefixes))
    env["GIT_CONFIG_COUNT"] = str(len(prefixes))
    for number, prefix in enumerate(prefixes):
        env[f"GIT_CONFIG_KEY_{number}"] = f"url.{_NO_PUSH_URL}/.pushInsteadOf"
        env[f"GIT_CONFIG_VALUE_{number}"] = prefix
    return env


def _delete_folder(folder: Path) -> None:
    full = _long_path(folder)
    failed: set[str] = set()
    while os.path.exists(full):
        try:
            shutil.rmtree(full)
        except OSError as error:
            path = str(error.filename)
            if path in failed:
                print(f"release-check: could not delete {folder}: {error}")
                return
            failed.add(path)
            with contextlib.suppress(OSError):  # Windows: clear the read-only flag
                os.chmod(path, stat.S_IRWXU)


def _long_path(folder: Path) -> str:
    """Windows otherwise cannot delete paths over 260 characters."""
    path = os.path.abspath(folder)
    if sys.platform != "win32" or path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


# --- boilerplate.release.check ---
"""Test the release script of the commit being pushed to the default branch."""


TIMEOUT_SECONDS = 60 * 60
_CONFIG = "boilerplate.toml"
_UNDECIDED = (
    "WARNING: release-check: nobody has decided whether this project needs a "
    "release script; in boilerplate.toml, under [release], set required = true "
    "or required = false, and commit it"
)
_NEEDS_311 = (
    "the release-check hook needs Python 3.11 or newer to read "
    f"{_CONFIG}; reinstall pre-commit with Python 3.11+ (for example "
    "`uv tool install --python 3.12 pre-commit`)"
)


def command_line(clone: Path, command: str, env: dict[str, str]) -> list[str]:
    args = shlex.split(command)
    local = clone / args[0]
    # An absolute path: Windows may be set not to search the current folder.
    found = (
        str(local) if local.is_file() else shutil.which(args[0], path=env.get("PATH"))
    )
    # `which` may answer relative to the current folder: that means the clone's.
    return [str(clone / found) if found else args[0], *args[1:], "--dry-run"]


def _stop_tree(process: subprocess.Popen[bytes]) -> None:
    """Stop the script and everything it started."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def _run_script(label: str, args: list[str], clone: Path, env: dict[str, str]) -> int:
    print(f"release-check: {label}: {shlex.join(args)}", flush=True)
    process = subprocess.Popen(
        args, cwd=clone, env=env, stdin=subprocess.DEVNULL, start_new_session=True
    )
    try:
        return process.wait(TIMEOUT_SECONDS)
    except BaseException:  # also Ctrl+C, which the new session does not receive
        _stop_tree(process)
        raise


def _clone_state(clone: Path) -> tuple[tuple[str, str], ...]:
    """What a dry run must leave as it was, each with the words for a change."""
    return (
        ("changed the current commit", run_git(clone, "rev-parse", "HEAD")),
        ("changed the tags", run_git(clone, "for-each-ref", "refs/tags")),
        (
            "left changes in the working tree",
            run_git(clone, "status", "--porcelain", "--untracked-files=normal"),
        ),
    )


def _test_runs(clone: Path, args: list[str], env: dict[str, str]) -> str | None:
    config = clone / _CONFIG
    original = config.read_bytes()
    config.write_bytes(original + b"\n# release refusal test\n")
    refused = _run_script("refusal test, must fail", args, clone, env)
    config.write_bytes(original)
    if not refused:
        return "the release script did not refuse uncommitted changes"
    before = _clone_state(clone)
    status = _run_script("dry run", args, clone, env)
    if status:
        return f"the dry run failed with exit code {status}"
    for (change, old), (_, new) in zip(before, _clone_state(clone), strict=True):
        if old != new:
            return f"the dry run {change}"
    return None


def problem_with(clone: Path, release: Release, env: dict[str, str]) -> str | None:
    """What is wrong with the release script in `clone`, or None."""
    entry = run_git(clone, "ls-tree", "HEAD", "--", release.script).split()
    if entry[1:2] != ["blob"]:
        return f"release.script {release.script!r} is not committed"
    try:
        return _test_runs(clone, command_line(clone, release.command, env), env)
    except OSError as error:
        return f"cannot start {release.command!r}: {error}"
    except subprocess.TimeoutExpired:
        minutes = TIMEOUT_SECONDS / 60
        return f"the release script was stopped after {minutes:g} minutes"


def _declaration(root: Path, commit: str) -> Release:
    """The `[release]` table as `commit` has it."""
    if not run_git(root, "ls-tree", commit, "--", _CONFIG):
        return Release()
    try:
        # Imported here: pre-commit may run on Python 3.9/3.10, which lack it.
        import tomllib
    except ImportError as error:
        raise ReleaseError(_NEEDS_311) from error
    try:
        raw = tomllib.loads(run_git(root, "show", f"{commit}:{_CONFIG}"))
    except tomllib.TOMLDecodeError as error:
        raise ReleaseError(f"{_CONFIG} is not valid TOML: {error}") from error
    table = raw.get("release")
    # Switched off: no other fault in the table may stop the push.
    if isinstance(table, dict) and table.get("required") is False:
        return Release(required=False)
    return parse_release(raw)


def _check(root: Path, branch: str) -> int:
    # The first push of a whole history sets only the local branch.
    pushed = (
        os.environ.get("PRE_COMMIT_TO_REF")
        or os.environ.get("PRE_COMMIT_LOCAL_BRANCH")
        or "HEAD"
    )
    commit = run_git(root, "rev-parse", "--verify", f"{pushed}^{{commit}}").strip()
    release = _declaration(root, commit)
    if release.required is None:
        print(_UNDECIDED)
        return 0
    if not release.required:
        print("release-check: release script not required")
        return 0
    with temporary_clone(root, commit, branch) as clone:
        problem = problem_with(clone, release, release_env(clone))
    if problem:
        print(f"release-check: {problem}", file=sys.stderr)
        return 1
    print("release-check: the release script passed")
    return 0


def _print_anything() -> None:
    """Escape what the output's encoding cannot hold, rather than crash."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="backslashreplace")


def main(argv: list[str], root: Path | None = None) -> int:
    _print_anything()
    parser = argparse.ArgumentParser(prog="release-check")
    parser.add_argument("--only-push-to", required=True, metavar="BRANCH")
    branch = parser.parse_args(argv).only_push_to
    target = os.environ.get("PRE_COMMIT_REMOTE_BRANCH")
    if target and target != f"refs/heads/{branch}":
        print(f"release-check: not a push to {branch}; skipped")
        return 0
    try:
        return _check(root or Path.cwd(), branch)
    except (GitError, ReleaseError) as error:
        print(f"release-check: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
