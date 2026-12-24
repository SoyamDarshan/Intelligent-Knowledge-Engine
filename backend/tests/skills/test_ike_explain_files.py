"""The /ike-explain skill files: what SKILL.md promises exists, and git can see the files."""

import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[3] / "skills" / "ike-explain"


def text(name: str) -> str:
    return (SKILL / name).read_text(encoding="utf-8")


def test_R1_the_skill_starts_only_when_books_or_ike_are_mentioned() -> None:
    header = text("SKILL.md").split("---")[1]
    assert "name: ike-explain" in header.splitlines()
    assert "mentions their books or IKE" in header
    assert "Not for a request that mentions neither." in header
    assert "disable-model-invocation" not in header


def test_R2_every_file_the_skill_names_exists() -> None:
    named = set(re.findall(r"`(\w+\.md)` in this skill's folder", text("SKILL.md")))
    assert named == {"quiz.md", "compare.md", "path.md", "questions.md"}
    assert all((SKILL / name).is_file() for name in named)


def test_R3_the_checkout_path_is_left_open() -> None:
    assert 'IKE="{{IKE_BACKEND}}"' in text("SKILL.md")
    assert not any("C:/" in text(path.name) for path in SKILL.glob("*.md"))


def test_R4_quotes_are_checked_by_the_command() -> None:
    assert '"$IKE/ike.py" check-quotes' in text("SKILL.md")


@pytest.mark.parametrize(
    ("name", "sentence"),
    [
        ("SKILL.md", "Use at most three such links, and explain every other term here."),
        ("quiz.md", "Ask one question per message, and wait for the answer."),
        ("questions.md", "in the section `## Your questions`"),
        ("compare.md", "solve one problem twice, once with each"),
        ("path.md", "Choose four to eight topics."),
    ],
)
def test_R5_each_feature_is_described(name: str, sentence: str) -> None:
    assert sentence in text(name)


def test_R6_git_does_not_ignore_the_markdown() -> None:
    assert (SKILL.parent / ".gitignore").read_text(encoding="utf-8").split() == ["!*.md"]
