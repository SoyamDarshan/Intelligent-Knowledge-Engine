"""The real backend tree obeys the size and layering rules written down in AGENTS.md."""

from pathlib import Path  # noqa: I001 baseline

import pytest

from boundary_rules import (
    ENV_ALLOWLIST,
    IMPORT_RULES,
    crowded_directories,
    environment_violations,
    import_violations,
    oversized_files,
    stale_allowlist_entries,
)

BACKEND = Path(__file__).resolve().parents[2]
APP = BACKEND / "app"
TESTS = BACKEND / "tests"


def listing(violations):
    return "\n" + "\n".join(f"  {v}" for v in violations)


@pytest.mark.parametrize("root", [APP, TESTS], ids=["app", "tests"])
def test_no_file_is_over_the_line_limit(root):
    assert not oversized_files(root), listing(oversized_files(root))


@pytest.mark.parametrize("root", [APP, TESTS], ids=["app", "tests"])
def test_no_directory_holds_too_many_files(root):
    assert not crowded_directories(root), listing(crowded_directories(root))


@pytest.mark.parametrize("rule", IMPORT_RULES, ids=lambda rule: rule.scope)
def test_import_rules_hold(rule):
    assert not import_violations(APP, rule), listing(import_violations(APP, rule))


def test_only_settings_reads_the_environment():
    assert not environment_violations(APP), listing(environment_violations(APP))


def test_every_environment_exception_is_still_needed_and_explained():
    assert stale_allowlist_entries(APP) == []
    assert all(reason.strip() for reason in ENV_ALLOWLIST.values())
