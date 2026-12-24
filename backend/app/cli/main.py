"""The entry of ``ike.py``: hand the arguments to the module that has the command."""

import sys

from app.cli import books, explain


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in explain.COMMANDS:
        return explain.main(args)
    return books.main(args)
