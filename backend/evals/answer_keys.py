"""The owner's answer keys: per question, the points a correct answer contains. No I/O.

The file is Markdown, so it can be corrected by hand: a ``## question`` line, then ``- point`` lines.
"""


def parse_keys(text: str) -> dict[str, tuple[str, ...]]:
    keys: dict[str, list[str]] = {}
    question = None
    for line in text.splitlines():
        if line.startswith("## "):
            question = line[3:].strip()
        elif question and line.startswith("- "):
            keys.setdefault(question, []).append(line[2:].strip())
    return {question: tuple(points) for question, points in keys.items()}
