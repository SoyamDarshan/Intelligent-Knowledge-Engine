# managed by boilerplate sha256=ffe0919f2205ecba59248bc92c640d8091f9fe238deffefe9ecd1be9df6fd4a2
"""Give a test run a temp folder of its own, deleted when the run ends.

pytest: in the top conftest.py, with this folder on pytest's `pythonpath`:
    pytest_plugins = ["boilerplate_test_temp"]
Any other command:
    python .boilerplate/boilerplate_test_temp.py -- COMMAND [ARGS...]

Loading the module does the work. The folder is <temp>/test-runs/<project>/r-*,
and TEMP, TMP and TMPDIR name it for this process and everything it starts. A
run started inside another run shares that run's folder. Each run first removes
this project's r-* folders older than 24 hours: what crashed runs left behind.
BOILERPLATE_KEEP_TEST_TEMP=1 keeps the folder (k-*) and prints its path.
A folder that cannot be made or deleted never fails the tests; its path and the
reason are printed.
"""

from __future__ import annotations

import atexit
import ctypes
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SHARED = "BOILERPLATE_TEST_TEMP"
KEEP = "BOILERPLATE_KEEP_TEST_TEMP"
PARENT = "test-runs"
MAX_AGE_SECONDS = 24 * 60 * 60
USAGE = "usage: boilerplate_test_temp.py -- COMMAND [ARGS...]"


def _say(text: str) -> None:
    """Print to stderr; when nobody reads that any more, the tests still run."""
    try:
        os.write(2, f"test temp: {text}\n".encode(errors="replace"))
    except OSError:
        pass


def _origin_name(git_dir: str) -> str:
    """The repo name in the `origin` URL, as on GitHub; empty without one."""
    try:
        config = Path(git_dir, "config").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    url = re.search(r'\[remote "origin"\][^\[]*?\burl[ \t]*=[ \t]*(.+)', config)
    if not url:
        return ""
    last = re.split(r"[/\\:]", url.group(1).strip().rstrip("/\\"))[-1]
    return re.sub(r"\.git$", "", last)


def project_name(helper: Path) -> str:
    """The repo's name on GitHub, else the main checkout's folder name.

    The same in a linked worktree. Reads `.git` itself: during a push, git's own
    variables can point elsewhere.
    """
    root = helper.resolve().parent.parent
    try:
        text = (root / ".git").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):  # a folder in the main checkout
        text = ""
    # The path can be relative to the worktree: `../../.git/worktrees/name`.
    link = text.partition("gitdir:")[2].strip()
    git_dir = os.path.normpath(os.path.join(root, link or ".git"))
    found = re.search(r"([^/\\]+)[/\\]\.git[/\\]worktrees[/\\]", git_dir)
    shared = re.sub(r"[/\\]worktrees[/\\][^/\\]+$", "", git_dir)
    for name in (_origin_name(shared), found.group(1) if found else root.name):
        if name not in ("", ".", ".."):  # would lead out of our own folder
            # Tests put temp paths into commands, where a space splits the path.
            return re.sub(r"\s+", "-", name)
    raise OSError(f"no project name for {root}")


def _is_real(path: str) -> bool:
    """False for a link or junction: what it points at is not ours to touch."""
    parent, name = os.path.split(path)
    expected = os.path.join(os.path.realpath(parent), name)
    return os.path.normcase(os.path.realpath(path)) == os.path.normcase(expected)


def _delete_read_only(path: str) -> None:
    """Windows: delete a read-only file or empty folder without changing it.

    Clearing the attribute would also clear it for the file's hard links elsewhere,
    such as the objects of a repo that a test cloned.
    """
    if sys.platform != "win32":
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    delete, share_all, open_existing = 0x00010000, 7, 3
    link_itself_or_folder = 0x00200000 | 0x02000000
    handle = ctypes.c_void_p(
        kernel.CreateFileW(
            path, delete, share_all, None, open_existing, link_itself_or_folder, None
        )
    )
    if handle.value == ctypes.c_void_p(-1).value:
        return
    disposition_ex, delete_posix_ignore_read_only = 21, ctypes.c_ulong(0x1 | 0x2 | 0x10)
    kernel.SetFileInformationByHandle(
        handle, disposition_ex, ctypes.byref(delete_posix_ignore_read_only), 4
    )
    kernel.CloseHandle(handle)


def _unlock(folder: str) -> bool:
    """Let the owner list and change `folder`; False when that was so already."""
    mode = os.lstat(folder).st_mode
    if not stat.S_ISDIR(mode) or mode & stat.S_IRWXU == stat.S_IRWXU:
        return False
    os.chmod(folder, stat.S_IMODE(mode) | stat.S_IRWXU)
    return True


def _force(_func: Any, path: str, _error: Any) -> None:
    """rmtree could not remove `path`: a read-only file or a locked folder.

    Only folders change their mode: a file shares its mode with its hard links.
    """
    try:
        if sys.platform == "win32":
            _delete_read_only(path)
            return
        _unlock(os.path.dirname(path))
        if _unlock(path):
            shutil.rmtree(path, **RMTREE_OPTIONS)
        elif stat.S_ISDIR(os.lstat(path).st_mode):
            os.rmdir(path)
        else:
            os.unlink(path)
    except OSError:
        pass  # `_delete` tries again, then says why


# The project's own Python may be older than 3.12.
RMTREE_OPTIONS: dict[str, Any] = {
    "onexc" if sys.hexversion >= 0x030C0000 else "onerror": _force
}


def _any_length(path: str) -> str:
    """Windows: the form of `path` without the limit of 260 characters.

    pnpm's `node_modules` goes past it, and Python then finds no file to delete.
    """
    path = os.path.abspath(path)
    if sys.platform != "win32" or path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):  # a network share
        return "\\\\?\\UNC" + path[1:]
    return "\\\\?\\" + path


def _delete(folder: str) -> None:
    path = _any_length(folder)
    try:
        for _ in range(3):
            shutil.rmtree(path, **RMTREE_OPTIONS)
            if not os.path.exists(path):
                return
            time.sleep(0.1)
        shutil.rmtree(path)
    except (OSError, RecursionError) as error:  # recursive before Python 3.12
        if os.path.exists(path):  # else another run removed it
            _say(f"could not delete {folder}: {getattr(error, 'strerror', error)}")


def _sweep(parent: str) -> None:
    for name in os.listdir(parent):
        path = os.path.join(parent, name)
        try:
            old = time.time() - os.lstat(path).st_mtime > MAX_AGE_SECONDS
        except OSError:
            continue  # another run is removing it
        if name.startswith("r-") and old and os.path.isdir(path) and _is_real(path):
            _delete(path)


def _parent_folder(project: str) -> str:
    path = tempfile.gettempdir()
    for name in (PARENT, project):
        path = os.path.join(path, name)
        os.makedirs(path, exist_ok=True)
        if not _is_real(path):
            raise OSError(f"{path} is a link")
    return path


def start(helper: Path) -> Path | None:
    """Make the run folder and use it; None when it is shared or cannot be made."""
    if os.path.isdir(os.environ.get(SHARED, "")):
        return None
    keep = os.environ.get(KEEP) == "1"
    try:
        parent = _parent_folder(project_name(helper))
        _sweep(parent)
        folder = tempfile.mkdtemp(prefix="k-" if keep else "r-", dir=parent)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        _say(f"using the normal temp folder: {error}")
        return None
    for name in ("TEMP", "TMP", "TMPDIR", SHARED):
        os.environ[name] = folder
    tempfile.tempdir = None  # drop the cached one
    if keep:
        _say(f"kept {folder}")
    else:
        owner = os.getpid()  # a forked child must not delete it
        atexit.register(lambda: os.getpid() == owner and _delete(folder))
    return Path(folder)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] != "--":
        print(USAGE, file=sys.stderr)
        return 2
    command = [shutil.which(argv[1]) or argv[1], *argv[2:]]  # finds .cmd shims
    try:
        return subprocess.run(command, check=False).returncode
    except OSError as error:
        _say(f"cannot run {argv[1]}: {error}")
        return 127


start(Path(__file__))

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
