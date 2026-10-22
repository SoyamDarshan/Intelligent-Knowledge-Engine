"""AGENTS.md states the same limits and settings the code and tests enforce."""

import re
from pathlib import Path

import pytest

from app.core.settings import settings
from app.services.chunking import strategy_names
from boundary_rules import ENV_ALLOWLIST, MAX_DIR_FILES, MAX_FILE_LINES

AGENTS = Path(__file__).resolve().parents[3] / "AGENTS.md"


@pytest.fixture(scope="module")
def agents_text():
    if not AGENTS.exists():
        pytest.skip("AGENTS.md not present in this checkout")
    return AGENTS.read_text(encoding="utf-8")


def test_line_limit_matches_rules(agents_text):
    match = re.search(r"Max (\d+) lines per file", agents_text)
    assert match, "AGENTS.md no longer states the per-file line limit"
    assert int(match.group(1)) == MAX_FILE_LINES


def test_directory_limit_matches_rules(agents_text):
    match = re.search(r"Max (\d+) files per module", agents_text)
    assert match, "AGENTS.md no longer states the per-directory file limit"
    assert int(match.group(1)) == MAX_DIR_FILES


def test_every_chunking_strategy_is_documented(agents_text):
    for name in strategy_names():
        assert f"`{name}`" in agents_text, f"strategy {name!r} missing from AGENTS.md"


def test_every_settings_variable_is_documented(agents_text):
    from pydantic_settings import BaseSettings

    missing = []
    for group in vars(settings).values():
        if not isinstance(group, BaseSettings):
            continue
        prefix = group.model_config.get("env_prefix", "") or ""
        for field in type(group).model_fields:
            name = f"{prefix}{field}".upper()
            if f"`{name}`" not in agents_text:
                missing.append(name)
    assert not missing, f"undocumented variables: {missing}"


def test_allowlisted_env_readers_are_named(agents_text):
    for path in ENV_ALLOWLIST:
        assert path in agents_text, f"{path} is allowlisted but not mentioned in AGENTS.md"
