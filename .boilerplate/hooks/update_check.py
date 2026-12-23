# managed by boilerplate sha256=d6307d04e76afa44f7b0ccdbb2697473d516063ad320ee03cc0d4c0e8bbe411e
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable
from pathlib import Path


# --- boilerplate.update_check.registry ---
"""The list of projects that use boilerplate, kept in the user's own folder.

Stdlib only: it is bundled into the update hook, so each commit in a project
keeps that project on the list.
"""


TEMP_DIR = tempfile.gettempdir()  # clones and copies in here are not projects


def projects_path() -> Path:
    override = os.environ.get("BOILERPLATE_PROJECTS")
    if override:
        return Path(override)
    return Path.home() / ".config" / "boilerplate" / "projects.json"


def load_projects() -> list[Path]:
    try:
        data = json.loads(projects_path().read_text(encoding="utf-8"))
        return [Path(entry) for entry in data if isinstance(entry, str)]
    except (OSError, ValueError, TypeError):
        return []


def save_projects(projects: list[Path]) -> None:
    path = projects_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps([str(p) for p in projects], indent=2) + "\n"
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass  # the list is a convenience: never fail a commit over it


def main_checkout(folder: Path) -> Path | None:
    """The repository's main folder, also when `folder` is a linked worktree."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--git-common-dir", "--show-toplevel"],
            cwd=folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        common, top = proc.stdout.splitlines()[:2]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    git_dir = (folder / common).resolve()
    return git_dir.parent if git_dir.name == ".git" else Path(top).resolve()


def _same(a: Path, b: Path) -> bool:
    return os.path.normcase(a) == os.path.normcase(b)


def record_project(folder: Path, *, asked: bool = False) -> bool:
    """Put the folder's repository on the list; False when it is not one.

    Temporary folders are left out unless the user asked for this one.
    """
    root = main_checkout(folder)
    if root is None:
        return False
    if not asked and root.is_relative_to(Path(TEMP_DIR).resolve()):
        return False
    projects = load_projects()
    if not any(_same(root, known) for known in projects):
        save_projects([*projects, root])
    return True


def forget_project(root: Path) -> None:
    save_projects([p for p in load_projects() if not _same(p, root)])


# --- boilerplate.update_check.hook ---
"""The boilerplate-update hook: stop a commit or push when boilerplate is outdated.

Stdlib only: `render` bundles this into one script in the target repo, which does
not have the boilerplate installed. It reads tags and local files and changes
nothing in the repo; `boilerplate update` does the update.
"""


REPO_URL = "https://github.com/SoyamDarshan/boilerplate"
CONFIG = "boilerplate.toml"
BRANCH = "boilerplate/bootstrap"
STATE = ".boilerplate/state.json"
CHECK_EVERY = 86_400  # seconds between two questions to GitHub
TIMEOUT = 10
NEVER = float("-inf")
# A temporary copy of the new version runs the update: an installed tool cannot
# replace itself while it is running (Windows leaves it broken).
UPDATE_COMMAND = "uvx --from git+{url}@v{version} boilerplate update"

_TAG = re.compile(r"refs/tags/v(\d+\.\d+\.\d+)$", re.MULTILINE)
_VERSION = re.compile(r"\d+(\.\d+)*")
_GITHUB = re.compile(r"(?:^|//|@)github\.com[:/]", re.IGNORECASE)


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def newest_tag(ls_remote: str) -> str | None:
    """The highest `vX.Y.Z` in `git ls-remote --tags` output."""
    tags: list[str] = _TAG.findall(ls_remote)
    return max(tags, key=_numbers) if tags else None


def fetch_latest() -> str | None:
    """Ask the remote for the newest release; None when it cannot be reached."""
    # Never stop a commit to ask for a password.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    # A file, not a pipe: on Windows the helper git starts keeps a pipe open after
    # git is killed, and reading it would wait far past the timeout.
    try:
        with tempfile.TemporaryFile() as out:
            subprocess.run(
                ["git", "ls-remote", "--tags", "--refs", REPO_URL],
                stdout=out,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=TIMEOUT,
                env=env,
            )
            out.seek(0)
            return newest_tag(out.read().decode("utf-8", "replace").replace("\r", ""))
    except (OSError, subprocess.SubprocessError):
        return None


def cache_path() -> Path:
    override = os.environ.get("BOILERPLATE_CACHE")
    if override:
        return Path(override)
    return Path.home() / ".cache" / "boilerplate" / "latest.json"


def _read_cache() -> tuple[float, str | None]:
    """(when GitHub was last asked, newest release then); (never, None) if unknown."""
    try:
        data = json.loads(cache_path().read_text(encoding="utf-8"))
        tag = data["tag"]
        if tag is not None and not _VERSION.fullmatch(tag):
            return NEVER, None
        return float(data["checked"]), tag
    except (OSError, ValueError, KeyError, TypeError):
        return NEVER, None


def write_cache(checked: float, tag: str | None) -> None:
    path = cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"checked": checked, "tag": tag}), "utf-8")
    except OSError:
        pass  # no cache only means asking again at the next commit


def latest_version(now: float, fetch: Callable[[], str | None]) -> str | None:
    """The newest release, asked for at most once a day, offline included."""
    checked, tag = _read_cache()
    if 0 <= now - checked < CHECK_EVERY:
        return tag
    tag = fetch() or tag
    write_cache(now, tag)
    return tag


def recorded_version(config_text: str) -> str | None:
    """The `version` line of boilerplate.toml, when it is a plain version."""
    try:
        value = tomllib.loads(config_text).get("version")
    except tomllib.TOMLDecodeError:
        return None
    if isinstance(value, str) and _VERSION.fullmatch(value):
        return value
    return None


def _is_current(version: str | None, latest: str) -> bool:
    return version is not None and _numbers(version) >= _numbers(latest)


def _git(root: Path, *args: str) -> str | None:
    """Output of a read-only git command, None when it fails."""
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.stdout if proc.returncode == 0 else None


def _default_branch(root: Path) -> str | None:
    try:
        text = (root / STATE).read_text(encoding="utf-8")
        name = json.loads(text)["default_branch"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return name if isinstance(name, str) else None


def _updated_refs(root: Path) -> list[str]:
    """Where an update that only needs merging can be.

    On GitHub the bootstrap branch counts once it is pushed: a local one alone
    means the push or the pull request failed, and `update` has to run again.
    """
    default = _default_branch(root)
    url = _git(root, "remote", "get-url", "origin") or ""
    if _GITHUB.search(url.strip()):
        refs = [f"origin/{BRANCH}"]
        refs += [f"origin/{default}", default] if default else []
        return refs
    return [BRANCH, *([default] if default else [])]


def update_waiting(root: Path, latest: str) -> bool:
    """True when the latest version already exists and only needs merging."""
    for ref in _updated_refs(root):
        text = _git(root, "show", f"{ref}:{CONFIG}")
        if text is not None and _is_current(recorded_version(text), latest):
            return True
    return False


def update_command(version: str) -> str:
    return UPDATE_COMMAND.format(url=REPO_URL, version=version)


def _notice(latest: str, recorded: str, action: str, stops: bool) -> str:
    end = "This push goes on; a push to the default branch will stop until "
    end += "the project is updated."
    if stops:
        end = (
            f"Then {action} again. To {action} once without updating, set "
            "SKIP=boilerplate-update."
        )
    return (
        f"boilerplate {latest} is out; this project is on {recorded}.\n"
        f"Run:  {update_command(latest)}\n{end}"
    )


def main(argv: list[str], root: Path | None = None) -> int:
    root = root or Path.cwd()
    if os.environ.get("CI") or os.environ.get("BOILERPLATE_CI"):
        return 0
    try:
        recorded = recorded_version((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return 0
    if recorded is None:
        return 0
    record_project(root)  # so `boilerplate update --all` finds it
    latest = latest_version(time.time(), fetch_latest)
    if latest is None or _is_current(recorded, latest):
        return 0
    if update_waiting(root, latest):
        return 0
    # Set by pre-commit during a push only.
    target = os.environ.get("PRE_COMMIT_REMOTE_BRANCH")
    stops = True
    if target:
        # An unknown default branch cannot be matched, so the push goes through.
        default = _default_branch(root)
        stops = default is not None and target == f"refs/heads/{default}"
    print(_notice(latest, recorded, "push" if target else "commit or push", stops))
    return 1 if stops else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
