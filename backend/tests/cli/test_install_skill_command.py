"""The ``install-skill`` command; the home folder is always a temporary one."""

import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from app.cli import explain
from app.cli.main import main

FILES = ["SKILL.md", "compare.md", "path.md", "questions.md", "quiz.md"]
CHECKOUT = Path(__file__).resolve().parents[3]
SOURCE = CHECKOUT / "skills" / "ike-explain"
BACKEND = (CHECKOUT / "backend").as_posix()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", lambda: folder)
    return folder


@pytest.fixture
def target(home):
    return home / ".claude" / "skills" / "ike-explain"


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A made-up checkout whose source files a test may change."""
    folder = tmp_path / "checkout"
    shutil.copytree(SOURCE, folder / "skills" / "ike-explain")
    monkeypatch.setattr(explain, "CHECKOUT", folder)
    return folder


def install(capsys, *args):
    code = main(["install-skill", *args])
    out, err = capsys.readouterr()
    return code, out, err


def assert_installed(result, target):
    code, out, err = result
    expected = {"skill": "ike-explain", "folder": str(target), "files": FILES}
    assert (code, json.loads(out), err) == (0, expected, "")
    assert sorted(path.name for path in target.iterdir()) == FILES


def snapshot(folder):
    return {str(p): p.read_bytes() if p.is_file() else None for p in folder.rglob("*")}


def link(folder, to):
    folder.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":  # a junction needs no privilege, a symlink does
        import _winapi

        _winapi.CreateJunction(str(to), str(folder))
    else:
        os.symlink(to, folder, target_is_directory=True)


def test_r7_first_install(target, capsys):
    assert_installed(install(capsys), target)


def test_r8_backend_is_filled_in(request, target, capsys):
    install(capsys)
    for name in FILES:
        source = (SOURCE / name).read_text(encoding="utf-8-sig")
        installed = (target / name).read_bytes()
        assert installed == source.replace("{{IKE_BACKEND}}", BACKEND).encode()
    assert BACKEND in (target / "SKILL.md").read_text(encoding="utf-8")

    # a byte order mark and CRLF line ends in a source file are dropped
    shutil.rmtree(target)
    checkout = request.getfixturevalue("checkout")
    source = checkout / "skills" / "ike-explain" / "quiz.md"
    source.write_bytes(b"\xef\xbb\xbfa {{IKE_BACKEND}}\r\nb {{IKE_BACKEND}}\r\n")
    install(capsys)
    path = (checkout / "backend").as_posix()
    assert (target / "quiz.md").read_bytes() == f"a {path}\nb {path}\n".encode()


@pytest.mark.parametrize(
    "skill", [b"name: ike-explain\n", b"---\r\nx: y\r\n  name: ike-explain \r\n"]
)
def test_r9_replaces_an_earlier_install(target, capsys, skill):
    target.mkdir(parents=True)
    (target / "SKILL.md").write_bytes(skill)
    for name in FILES[1:]:
        (target / name).write_text("old", encoding="utf-8")
    (target / "mine.txt").write_text("kept", encoding="utf-8")
    code, _, err = install(capsys)
    assert (code, err) == (0, "")
    for name in FILES:
        source = (SOURCE / name).read_text(encoding="utf-8-sig")
        installed = (target / name).read_bytes()
        assert installed == source.replace("{{IKE_BACKEND}}", BACKEND).encode()
    assert (target / "mine.txt").read_text(encoding="utf-8") == "kept"


def other_name(target):
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("name: ike-explain-2\n", encoding="utf-8")


def not_utf8(target):
    target.mkdir(parents=True)
    (target / "SKILL.md").write_bytes(b"name: ike-explain\ncaf\xe9\n")


def skill_is_a_folder(target):
    (target / "SKILL.md").mkdir(parents=True)


def other_files_only(target):
    target.mkdir(parents=True)
    (target / "quiz.md").write_text("mine", encoding="utf-8")


def target_is_a_file(target):
    target.parent.mkdir(parents=True)
    target.write_text("mine", encoding="utf-8")


@pytest.mark.parametrize(
    "make", [other_name, not_utf8, skill_is_a_folder, other_files_only, target_is_a_file]
)
def test_r10_not_the_skill(home, target, capsys, make):
    make(target)
    before = snapshot(home)
    message = f"error: {target} is not the ike-explain skill; move it away first\n"
    assert install(capsys) == (2, "", message)
    assert snapshot(home) == before


@pytest.mark.parametrize("content", [None, b"caf\xe9"])
def test_r11_bad_source_file(checkout, home, target, capsys, content):
    source = checkout / "skills" / "ike-explain"
    for name in ("path.md", "quiz.md"):
        (source / name).unlink()
        if content is not None:
            (source / name).write_bytes(content)
    other_name(target)  # the source is checked before the target
    before = snapshot(home)
    message = f"error: missing or unreadable skill file: {source / 'path.md'}\n"
    assert install(capsys) == (2, "", message)
    assert snapshot(home) == before


def test_r12_write_fails(home, target, capsys, monkeypatch):
    # a file in the way
    (home / ".claude").write_text("mine", encoding="utf-8")
    code, out, err = install(capsys)
    assert (code, out) == (3, "")
    assert err.startswith(f"error: cannot write {target}: ")
    assert err.count("\n") == 1
    (home / ".claude").unlink()

    # the system refuses the write
    def fail(*_args, **_kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "write_text", fail)
    message = f"error: cannot write {target}: Permission denied\n"
    assert install(capsys) == (3, "", message)


def test_r16_empty_folder(target, capsys):
    target.mkdir(parents=True)
    assert_installed(install(capsys), target)


def test_r13_target_links_to_the_source(checkout, target, capsys):
    source = checkout / "skills" / "ike-explain"
    link(target, source)
    before = snapshot(source)
    assert install(capsys) == (2, "", f"error: {target} is the source itself\n")
    assert snapshot(source) == before


@pytest.mark.parametrize("args", [["now"], ["--force"]])
def test_r14_an_argument(home, capsys, args):
    with pytest.raises(SystemExit) as stopped:
        main(["install-skill", *args])
    out, err = capsys.readouterr()
    assert (stopped.value.code, out) == (2, "")
    assert err.startswith("usage: ike install-skill")
    assert list(home.iterdir()) == []


def test_r15_another_markdown_file(checkout, target, capsys):
    (checkout / "skills" / "ike-explain" / "notes.md").write_text("x", encoding="utf-8")
    assert_installed(install(capsys), target)
