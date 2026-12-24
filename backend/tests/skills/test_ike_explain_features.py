"""The feature files of the /ike-explain skill: the rules other files and saved data rely on."""

from pathlib import Path

SKILLS = Path(__file__).resolve().parents[3] / "skills"
FEATURES = ("quiz.md", "questions.md", "compare.md", "path.md")


def text(name: str) -> str:
    return (SKILLS / "ike-explain" / name).read_text(encoding="utf-8")


def in_order(name: str, parts: list[str]) -> bool:
    places = [text(name).find(part) for part in parts]
    return -1 not in places and places == sorted(places)


def test_r1_git_sees_the_markdown_files() -> None:
    assert (SKILLS / ".gitignore").read_text(encoding="utf-8").splitlines() == ["!*.md"]


def test_r2_a_quiz_has_four_questions_and_grows_its_gaps() -> None:
    assert "Prepare four questions from it, and only from it:" in text("quiz.md")
    assert "| Date | Topic | Right | Missed | Next |" in text("quiz.md")
    assert in_order("quiz.md", ["| tomorrow |", "| in 3 days |", "| in 7 days |", "| `done` |"])


def test_r3_an_answer_is_kept_before_the_check_section() -> None:
    place = "in the section `## Your questions`, placed directly before `## How this was checked`"
    assert place in text("questions.md")


def test_r4_a_comparison_solves_the_same_problem_with_both() -> None:
    headings = ["The same problem", "With <A>", "With <B>", "Side by side", "Which to choose"]
    assert in_order("compare.md", [f"| `## {heading}` |" for heading in headings])


def test_r5_a_path_lists_topics_in_order_and_explains_none() -> None:
    assert "It explains none of the topics itself." in text("path.md")
    headings = ["Where this leads", "The order", "The topics", "How this was checked"]
    assert in_order("path.md", [f"| `## {heading}` |" for heading in headings])


def test_r6_no_feature_file_names_a_folder_of_one_computer() -> None:
    assert not any(":/" in text(name) or ":\\" in text(name) for name in FEATURES)
