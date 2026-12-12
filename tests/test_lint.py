from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "lint" / "check_rules.py"


def lint_module():
    spec = importlib.util.spec_from_file_location("check_rules", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_unlisted_skill_is_reported(tmp_path: Path) -> None:
    (tmp_path / "skills" / "alpha").mkdir(parents=True)
    (tmp_path / "skills" / "beta").mkdir()
    (tmp_path / "README.md").write_text("# Project\n\n- `alpha`\n", encoding="utf-8")

    problems = lint_module().check_skill_coverage(tmp_path)

    assert problems == ["README.md: does not mention the `beta` skill"]


def test_listed_skill_passes(tmp_path: Path) -> None:
    (tmp_path / "skills" / "alpha").mkdir(parents=True)
    (tmp_path / "README.md").write_text("# Project\n\n- `alpha`\n", encoding="utf-8")

    assert lint_module().check_skill_coverage(tmp_path) == []


def test_hidden_directories_are_ignored(tmp_path: Path) -> None:
    (tmp_path / "skills" / "alpha").mkdir(parents=True)
    (tmp_path / "skills" / ".cache").mkdir()
    (tmp_path / "README.md").write_text("# Project\n\n- `alpha`\n", encoding="utf-8")

    assert lint_module().check_skill_coverage(tmp_path) == []
