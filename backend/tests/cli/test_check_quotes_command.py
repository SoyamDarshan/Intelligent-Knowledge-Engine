"""The ``check-quotes`` command, run against a small made-up store in a temporary folder."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app.cli import books
from app.cli.main import main
from app.core.settings import settings
from app.services.bookstore.catalog import Catalog
from app.services.bookstore.pieces import Piece

NOT_FOUND = "quote not found on the cited pages"
TEXT = "A lease is a lock with a timeout.\nThe holder must renew it."
GOOD = '[^1]: *Book*, PDF page 1: "A lease is a lock with a timeout."'
ALSO_GOOD = '[^2]: *Book*, PDF page 1: "The holder must renew it."'
BAD = '[^2]: *Book*, PDF page 1: "The holder may renew it."'


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    monkeypatch.setattr(settings.books, "data_dir", folder)
    monkeypatch.chdir(tmp_path)
    return folder


@pytest.fixture
def store(data_dir):
    catalog = Catalog(data_dir / "books.db")
    catalog.add("book.pdf", "Book", "hash", None, 9, [Piece(0, 1, 0, TEXT)])
    catalog.close()
    return data_dir


def write(name, *lines):
    Path(name).write_text("\n".join(lines), encoding="utf-8")
    return name


def check(capsys, name):
    code = main(["check-quotes", name])
    out, err = capsys.readouterr()
    return code, out, err


def report(name, checked, problems=()):
    return {"file": str(Path(name).resolve()), "checked": checked, "problems": list(problems)}


@pytest.mark.parametrize("text", ["", "Plain text."])
def test_R28_no_footnote(store, capsys, text):
    code, out, err = check(capsys, write("a.md", text))
    assert (code, json.loads(out), err) == (0, report("a.md", 0), "")


def test_R29_byte_order_mark_and_crlf(store, capsys):
    Path("a.md").write_bytes(b"\xef\xbb\xbf" + f"{GOOD}\r\n{ALSO_GOOD}\r\n".encode())
    code, out, err = check(capsys, "a.md")
    assert (code, json.loads(out), err) == (0, report("a.md", 2), "")


def test_R30_not_a_database(data_dir, capsys):
    data_dir.mkdir()
    (data_dir / "books.db").write_bytes(b"this is not a database, only some text\n" * 20)
    code, out, err = check(capsys, write("a.md", GOOD))
    assert (code, out) == (3, "")
    assert err == "error: book store unavailable: file is not a database\n"


def test_R19_two_good_quotes(store, capsys):
    code, out, err = check(capsys, write("a.md", GOOD, ALSO_GOOD))
    assert (code, json.loads(out), err) == (0, report("a.md", 2), "")


def test_R20_a_failed_quote(store, capsys):
    code, out, err = check(capsys, write("a.md", GOOD, BAD))
    expected = report("a.md", 2, [{"note": "2", "problem": NOT_FOUND}])
    assert (code, json.loads(out), err) == (1, expected, "")


@pytest.mark.parametrize("name", ["./missing.md", "folder", "latin.md"])
def test_R21_cannot_read(store, capsys, name):
    Path("folder").mkdir()
    Path("latin.md").write_bytes(b"caf\xe9")
    assert check(capsys, name) == (2, "", f"error: cannot read {name}\n")


@pytest.mark.parametrize("database", [False, True])
def test_R22_no_books(data_dir, capsys, database):
    if database:
        Catalog(data_dir / "books.db").close()
    result = check(capsys, write("a.md", GOOD))
    assert result == (3, "", "error: no books are loaded; run ingest first\n")
    assert (data_dir / "books.db").exists() is database
    assert data_dir.exists() is database


@pytest.mark.parametrize("args", [[], ["a.md", "b.md"], ["--strict", "a.md"]])
def test_R23_wrong_arguments(store, capsys, args):
    with pytest.raises(SystemExit) as stopped:
        main(["check-quotes", *args])
    out, err = capsys.readouterr()
    assert (stopped.value.code, out) == (2, "")
    assert err.startswith("usage: ")


@pytest.mark.parametrize(
    "args", [["books"], ["search", "check-quotes"], ["ingest", "a"], ["--help"], []]
)
def test_R24_other_commands(monkeypatch, args):
    seen = []
    monkeypatch.setattr(books, "main", lambda argv: seen.append(argv) or 7)
    assert main(args) == 7
    monkeypatch.setattr(sys, "argv", ["ike.py", *args])
    assert main() == 7
    assert seen == [args, args]


def test_unreadable_file_is_reported_before_the_store(data_dir, capsys):
    assert check(capsys, "missing.md") == (2, "", "error: cannot read missing.md\n")


def test_database_error_on_a_later_read(store, capsys, monkeypatch):
    def fail(*_):
        raise sqlite3.DatabaseError("database disk image is malformed")

    monkeypatch.setattr(Catalog, "text_on_page", fail)
    code, out, err = check(capsys, write("a.md", GOOD))
    assert (code, out) == (3, "")
    assert err == "error: book store unavailable: database disk image is malformed\n"


def test_ike_writes_utf8(store, tmp_path):
    write("ü.md", '[^é]: *Bøøk ✓*, PDF page 1: "A lease"')
    ike = Path(__file__).parents[2] / "ike.py"
    env = {**os.environ, "BOOKS_DATA_DIR": str(store), "PYTHONIOENCODING": "cp1252"}
    run = subprocess.run(
        [sys.executable, str(ike), "check-quotes", "ü.md"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
    )
    assert run.returncode == 1
    output = json.loads(run.stdout.decode("utf-8"))
    assert output == report("ü.md", 1, [{"note": "é", "problem": "no such book: Bøøk ✓"}])
