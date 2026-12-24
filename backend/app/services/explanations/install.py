"""Copy the ike-explain skill into the skills folder of a home folder."""

from pathlib import Path

SKILL = "ike-explain"
SKILL_FILES = ("SKILL.md", "compare.md", "path.md", "questions.md", "quiz.md")
_PLACEHOLDER = "{{IKE_BACKEND}}"


class InstallError(Exception):
    """Why nothing was written."""


def skill_folder(home: Path) -> Path:
    return home / ".claude" / "skills" / SKILL


def install_skill(source: Path, home: Path, backend: Path) -> list[str]:
    """Write the skill files, ``SKILL.md`` first, and return their names.

    An ``OSError`` means the target could not be written.
    """
    texts = {name: _source_text(source / name) for name in SKILL_FILES}
    target = skill_folder(home)
    _check_target(source, target)
    target.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        filled = text.replace(_PLACEHOLDER, backend.as_posix())
        (target / name).write_text(filled, encoding="utf-8", newline="\n")
    return list(texts)


def _source_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise InstallError(f"missing or unreadable skill file: {path}") from error


def _check_target(source: Path, target: Path) -> None:
    """Refuse a target that is the source, or that holds something else."""
    if not target.exists():
        return
    if target.samefile(source):
        raise InstallError(f"{target} is the source itself")
    if not (target.is_dir() and _may_be_replaced(target)):
        raise InstallError(f"{target} is not the {SKILL} skill; move it away first")


def _may_be_replaced(folder: Path) -> bool:
    """An empty folder, or one whose ``SKILL.md`` names this skill."""
    try:
        text = (folder / "SKILL.md").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return not any(folder.iterdir())
    except (OSError, UnicodeDecodeError):
        return False
    return any(line.strip() == f"name: {SKILL}" for line in text.splitlines())
