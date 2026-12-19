"""The rule checkers detect what they claim to, shown on small made-up trees."""

from pathlib import Path

import pytest

from boundary_rules import (
    IMPORT_RULES,
    ImportRule,
    crowded_directories,
    environment_violations,
    import_violations,
    oversized_files,
    reads_environment,
    stale_allowlist_entries,
)


def write(root: Path, rel: str, text: str = "") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def rule_for(scope):
    return next(rule for rule in IMPORT_RULES if rule.scope == scope)


class TestSizeRules:
    def test_a_file_over_the_limit_is_flagged_and_one_at_the_limit_is_not(self, tmp_path):
        write(tmp_path, "big.py", "x = 1\n" * 701)
        write(tmp_path, "ok.py", "x = 1\n" * 700)

        assert [v.path for v in oversized_files(tmp_path)] == ["big.py"]

    def test_the_limit_can_be_changed(self, tmp_path):
        write(tmp_path, "a.py", "x = 1\n" * 5)

        assert oversized_files(tmp_path, max_lines=4) and not oversized_files(tmp_path, 5)

    def test_a_directory_over_the_limit_is_flagged_and_one_at_the_limit_is_not(self, tmp_path):
        for i in range(11):
            write(tmp_path, f"crowded/m{i}.py")
        for i in range(10):
            write(tmp_path, f"fine/m{i}.py")

        assert [v.path for v in crowded_directories(tmp_path)] == ["crowded"]

    def test_init_files_and_cache_directories_do_not_count(self, tmp_path):
        for i in range(10):
            write(tmp_path, f"pkg/m{i}.py")
        write(tmp_path, "pkg/__init__.py")
        for i in range(20):
            write(tmp_path, f"pkg/__pycache__/c{i}.py")

        assert crowded_directories(tmp_path) == []

    def test_files_in_subdirectories_are_counted_per_directory(self, tmp_path):
        for i in range(6):
            write(tmp_path, f"a/m{i}.py")
            write(tmp_path, f"a/sub/n{i}.py")

        assert crowded_directories(tmp_path) == []


class TestImportRules:
    def test_settings_may_use_pydantic_and_the_standard_library(self, tmp_path):
        write(tmp_path, "core/settings/a.py", "import os\nfrom pydantic import Field\n")

        assert import_violations(tmp_path, rule_for("core/settings")) == []

    def test_settings_must_not_import_the_rest_of_the_app(self, tmp_path):
        write(tmp_path, "core/settings/a.py", "from app.services.vector_store import x\n")

        found = import_violations(tmp_path, rule_for("core/settings"))

        assert [(v.path, "app.services.vector_store" in v.message) for v in found] == [
            ("core/settings/a.py", True)
        ]

    def test_a_package_that_only_starts_with_an_allowed_name_is_not_allowed(self, tmp_path):
        write(tmp_path, "core/settings/a.py", "import pydantic_extra_types\n")

        assert import_violations(tmp_path, rule_for("core/settings"))

    def test_chunking_strategies_may_use_only_the_standard_library_and_each_other(self, tmp_path):
        write(
            tmp_path, "services/chunking/a.py", "import re\nfrom app.services.chunking.b import B\n"
        )
        write(tmp_path, "services/chunking/c.py", "import qdrant_client\n")

        found = import_violations(tmp_path, rule_for("services/chunking"))

        assert [v.path for v in found] == ["services/chunking/c.py"]

    def test_only_the_registry_may_read_the_chunking_settings(self, tmp_path):
        text = "from app.core.settings.chunking import ChunkingSettings\n"
        write(tmp_path, "services/chunking/registry.py", text)
        write(tmp_path, "services/chunking/section.py", text)

        found = import_violations(tmp_path, rule_for("services/chunking"))

        assert [v.path for v in found] == ["services/chunking/section.py"]

    def test_only_the_recursive_strategy_may_use_langchain(self, tmp_path):
        write(tmp_path, "services/chunking/recursive.py", "from langchain.text_splitter import X\n")
        write(tmp_path, "services/chunking/fixed.py", "from langchain.text_splitter import X\n")
        write(tmp_path, "services/chunking/other.py", "import langchain_community\n")

        found = import_violations(tmp_path, rule_for("services/chunking"))

        assert sorted(v.path for v in found) == [
            "services/chunking/fixed.py",
            "services/chunking/other.py",
        ]

    def test_services_must_not_import_the_api_layer(self, tmp_path):
        write(tmp_path, "services/ok.py", "from app.core.settings import settings\n")
        write(tmp_path, "services/chunking/bad.py", "from app.api.endpoints import chat\n")

        found = import_violations(tmp_path, rule_for("services"))

        assert [v.path for v in found] == ["services/chunking/bad.py"]

    @pytest.mark.parametrize(
        "statement",
        [
            "import qdrant_client",
            "from qdrant_client.http import models",
            "import litellm",
            "from langchain_community.embeddings import OllamaEmbeddings",
            "import langchain",
        ],
    )
    def test_the_api_layer_must_not_use_the_backing_libraries_directly(self, tmp_path, statement):
        write(tmp_path, "api/endpoints/x.py", statement + "\n")

        assert import_violations(tmp_path, rule_for("api"))

    def test_the_api_layer_may_use_services_and_fastapi(self, tmp_path):
        write(
            tmp_path,
            "api/endpoints/x.py",
            "from fastapi import APIRouter\nfrom app.services.llm import y\n",
        )

        assert import_violations(tmp_path, rule_for("api")) == []

    def test_imports_inside_functions_are_found(self, tmp_path):
        write(tmp_path, "api/x.py", "def f():\n    import litellm\n")

        assert import_violations(tmp_path, rule_for("api"))

    def test_relative_imports_are_ignored(self, tmp_path):
        write(tmp_path, "services/chunking/a.py", "from .b import c\n")

        assert import_violations(tmp_path, rule_for("services/chunking")) == []

    def test_a_custom_rule_with_an_allow_list_and_a_file_exception(self, tmp_path):
        rule = ImportRule("pkg", allow=("good",), file_allow={"pkg/special.py": ("extra",)})
        write(tmp_path, "pkg/a.py", "import good\nimport extra\n")
        write(tmp_path, "pkg/special.py", "import good\nimport extra\n")

        assert [v.path for v in import_violations(tmp_path, rule)] == ["pkg/a.py"]


class TestEnvironmentRules:
    @pytest.mark.parametrize(
        "source",
        [
            "import os\nx = os.environ['A']\n",
            "import os\nx = os.environ.get('A')\n",
            "import os\nx = os.getenv('A')\n",
            "from os import environ\n",
            "from os import getenv as g\n",
        ],
    )
    def test_each_way_of_reading_the_environment_is_detected(self, tmp_path, source):
        path = write(tmp_path, "services/x.py", source)

        assert reads_environment(path)
        assert [v.path for v in environment_violations(tmp_path)] == ["services/x.py"]

    def test_plain_os_use_is_not_flagged(self, tmp_path):
        write(tmp_path, "services/x.py", "import os\nos.makedirs('a')\npath = os.path.join('a')\n")

        assert environment_violations(tmp_path) == []

    def test_the_settings_package_may_read_the_environment(self, tmp_path):
        write(tmp_path, "core/settings/x.py", "import os\nx = os.environ\n")

        assert environment_violations(tmp_path) == []

    def test_an_allow_listed_file_is_not_flagged(self, tmp_path):
        write(tmp_path, "services/x.py", "import os\nx = os.getenv('A')\n")

        assert environment_violations(tmp_path, {"services/x.py": "reason"}) == []

    def test_an_allow_list_entry_that_is_no_longer_needed_is_reported(self, tmp_path):
        write(tmp_path, "services/clean.py", "x = 1\n")
        write(tmp_path, "services/dirty.py", "import os\nx = os.getenv('A')\n")
        allowlist = {
            "services/clean.py": "r",
            "services/dirty.py": "r",
            "services/missing.py": "r",
        }

        assert stale_allowlist_entries(tmp_path, allowlist) == [
            "services/clean.py",
            "services/missing.py",
        ]


def test_a_clean_tree_has_no_violations_at_all(tmp_path):
    write(tmp_path, "core/settings/a.py", "from pydantic import Field\n")
    write(tmp_path, "services/chunking/b.py", "import re\n")
    write(tmp_path, "services/c.py", "from app.core.settings import settings\n")
    write(tmp_path, "api/d.py", "from app.services.c import x\n")

    assert oversized_files(tmp_path) == [] and crowded_directories(tmp_path) == []
    assert all(import_violations(tmp_path, rule) == [] for rule in IMPORT_RULES)
    assert environment_violations(tmp_path) == []
