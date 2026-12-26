# managed by boilerplate sha256=45cd986acb777ba7463dd661b15032cfd78ec0824ac1f0b65d85aafde571c714
"""Run a hook command; handle a missing tool the same way on Windows and Linux.

Usage: warn-if-missing.py [--require] [--hint TEXT] [--cd FOLDER]
           [--skip-unless-file NAME[,NAME...] --skip-message TEXT]
           [--semgrepignore] [--own-temp] [--only-push-to BRANCH]
           TOOL -- COMMAND [ARGS...]

--only-push-to: during a push to any other branch, say so on stdout and exit 0
before anything else. The push target (PRE_COMMIT_REMOTE_BRANCH) decides, not
the current branch. Without a push (by hand, in CI) the hook runs.

--cd: run COMMAND in FOLDER (relative to the repo root), the module folder of a
repo whose code sits in a subfolder such as backend/.

--skip-unless-file: when the tree (without SKIP_DIRS) has no file with any of these
names, print the --skip-message on stdout and exit 0 first, locally and in CI.

--semgrepignore: COMMAND ends with `--files`, after which pre-commit appends the
file names. Semgrep scans every file named to it, even an ignored one, so the
names that `.semgrepignore` covers are removed first (git reads the file, and
any nested one, as gitignore rules). Without a `.semgrepignore` in the root,
semgrep's own default list is used. When no name is left, COMMAND is not run.

--own-temp: run COMMAND (the tests) through ../boilerplate_test_temp.py.

TOOL missing (or TOOL is docker and the daemon is not running):
  - default: print a visible WARNING on stderr and exit 0 (hook skipped)
  - --require, or BOILERPLATE_CI=1 in the environment: print an ERROR with the
    install hint on stderr and exit 1
TOOL present: run COMMAND and exit with its exit code.

Stall guard (TOOL docker only): a Docker run that prints nothing for
BOILERPLATE_STALL_MINUTES (default 10) is stopped (its container too) and run
once more; a second stall ends the hook with exit 1 and names the image. A run
that is slow but keeps printing goes on. `docker info` gets 30 seconds to answer.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import IO

SKIP_DIRS = {".git", "node_modules", "target", ".venv", "venv", "__pycache__"}
USAGE = (
    "usage: warn-if-missing.py [--require] [--hint TEXT] [--cd FOLDER] "
    "[--skip-unless-file NAMES --skip-message TEXT] [--semgrepignore] "
    "[--own-temp] [--only-push-to BRANCH] TOOL -- COMMAND..."
)
STALL_ENV = "BOILERPLATE_STALL_MINUTES"
STALL_MINUTES = 10.0
PROBE_SECONDS = 30
STALLED = -1
# `docker run` options that take a value: the image is the first other argument.
DOCKER_VALUE_OPTIONS = {"-v", "--volume", "-w", "--workdir", "-e", "--env", "--name"}
IGNORE_FILE = ".semgrepignore"
FLAGS = ("--require", "--semgrepignore", "--own-temp")
FILES_MARKER = "--files"
# What semgrep ignores when a project has no .semgrepignore.
_IGNORES = (
    "build/ vendor/ dist/ *.min.js .env/ .tox/ node_modules/ .npm/ .yarn/ .venv/ "
    "_opam/ _build/ _cargo/ test/ tests/ testsuite/ *_test.go"
)
DEFAULT_IGNORES = tuple(_IGNORES.split())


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


def _skip_reason(
    branch: str | None, only_files: str | None, skip_message: str
) -> str | None:
    """Why the hook has nothing to do here, or None when it has to run."""
    target = os.environ.get("PRE_COMMIT_REMOTE_BRANCH")
    if branch is not None and target and target != f"refs/heads/{branch}":
        return f"not a push to {branch}; skipped"
    if only_files is not None:
        wanted = {n for n in only_files.split(",") if n}
        if not _has_any_file(wanted):
            return skip_message or f"no {only_files} found, nothing to check"
    return None


def _missing(tool: str) -> str | None:
    if shutil.which(tool) is None:
        return f"{tool} is not installed"
    if tool == "docker":
        try:
            probe = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                check=False,
                timeout=PROBE_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return f"docker did not answer `docker info` within {PROBE_SECONDS}s"
        if probe.returncode != 0:
            return "docker is installed but the daemon is not running"
    return None


def stall_minutes() -> float:
    try:
        value = float(os.environ.get(STALL_ENV, STALL_MINUTES))
    except ValueError:
        return STALL_MINUTES
    return value if value > 0 else STALL_MINUTES


def docker_image(command: list[str]) -> str | None:
    """The image a `docker run` command starts, without registry and digest."""
    if len(command) < 2 or command[1] != "run":
        return None
    args = iter(command[2:])
    for arg in args:
        if arg in DOCKER_VALUE_OPTIONS:
            next(args, None)
        elif not arg.startswith("-"):
            return arg.split("@")[0].split("/")[-1].split(":")[0]
    return None


def _copy(source: IO[bytes], sink: IO[bytes], seen: list[float]) -> None:
    """Pass a child's output through as it comes and note when it last came."""
    for chunk in iter(lambda: os.read(source.fileno(), 4096), b""):
        seen[0] = time.monotonic()
        sink.write(chunk)
        sink.flush()


def run_watched(command: list[str], cwd: str | None, window: float) -> int:
    """Run `command`; STALLED when it prints nothing for `window` seconds."""
    proc = subprocess.Popen(
        command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    seen = [time.monotonic()]
    pipes = [(proc.stdout, sys.stdout.buffer), (proc.stderr, sys.stderr.buffer)]
    threads = [
        threading.Thread(target=_copy, args=(src, dst, seen), daemon=True)
        for src, dst in pipes
    ]
    for thread in threads:
        thread.start()
    while proc.poll() is None:
        if time.monotonic() - seen[0] > window:
            proc.kill()
            proc.wait()
            return STALLED
        time.sleep(0.2)
    for thread in threads:
        thread.join(timeout=5)
    return proc.returncode


def _kill_container(name: str) -> None:
    try:
        subprocess.run(
            ["docker", "kill", name],
            capture_output=True,
            check=False,
            timeout=PROBE_SECONDS,
        )
    except subprocess.TimeoutExpired:
        pass


def run_docker(command: list[str], cwd: str | None) -> int:
    """Run a Docker command under the stall guard: one retry, then a clear error."""
    image = docker_image(command)
    label = image or " ".join(command[1:3])
    minutes = stall_minutes()
    for attempt in (1, 2):
        cmd = list(command)
        name = None
        if image is not None:
            name = f"boilerplate-{image}-{os.getpid()}-{attempt}"
            cmd[2:2] = ["--name", name]
        code = run_watched(cmd, cwd, minutes * 60)
        if code != STALLED:
            return code
        if name is not None:
            _kill_container(name)
        if attempt == 1:
            print(
                f"WARNING: {label} printed nothing for {minutes:g} min; "
                "stopped it, running it once more",
                file=sys.stderr,
            )
    print(
        f"ERROR: {label} stalled: no output for {minutes:g} min, twice. Check that "
        f"Docker is responsive (`docker ps`), or raise {STALL_ENV}.",
        file=sys.stderr,
    )
    return 1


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


def _in_own_temp(command: list[str]) -> list[str]:
    helper = Path(__file__).resolve().parent.parent / "boilerplate_test_temp.py"
    if helper.is_file():
        return [sys.executable, str(helper), "--", *command]
    print(f"test temp: using the normal one: no {helper}", file=sys.stderr)
    return command


def _run_tool(tool: str, command: list[str], cwd: str | None) -> int:
    command = [a.replace("{cwd}", os.getcwd()) for a in command]
    command[0] = shutil.which(command[0]) or command[0]  # finds .cmd shims
    if tool == "docker":
        return run_docker(command, cwd)
    return subprocess.run(command, check=False, cwd=cwd).returncode


def main(argv: list[str]) -> int:
    if "--" not in argv:
        print(USAGE, file=sys.stderr)
        return 2
    split = argv.index("--")
    head, command = argv[:split], argv[split + 1 :]
    require = "--require" in head
    scoped = "--semgrepignore" in head
    own_temp = "--own-temp" in head
    head = [a for a in head if a not in FLAGS]
    hint = _take_option(head, "--hint") or ""
    folder = _take_option(head, "--cd")
    only_files = _take_option(head, "--skip-unless-file")
    skip_message = _take_option(head, "--skip-message") or ""
    branch = _take_option(head, "--only-push-to")
    if len(head) != 1 or not command or branch == "":
        print(USAGE, file=sys.stderr)
        return 2
    skipped = _skip_reason(branch, only_files, skip_message)
    if skipped is not None:
        print(skipped)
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
        command = _in_own_temp(command) if own_temp else command
        return _run_tool(tool, command + files, folder or None)
    suffix = f" Install: {hint}" if hint else ""
    if require or os.environ.get("BOILERPLATE_CI") == "1":
        print(f"ERROR: {problem}; this hook cannot run.{suffix}", file=sys.stderr)
        return 1
    print(f"WARNING: {problem}; SKIPPING this check.{suffix}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
