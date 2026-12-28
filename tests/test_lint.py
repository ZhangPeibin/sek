from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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


def _skill(tmp_path: Path) -> Path:
    skill = tmp_path / "skills" / "demo"
    (skill / "references").mkdir(parents=True)
    (skill / "assets").mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: demo\ndescription: test\n---\n\n# Demo\n", encoding="utf-8"
    )
    (skill / "references" / "to-demo.md").write_text("# Demo Stage\n", encoding="utf-8")
    (skill / "references" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (skill / "assets" / "verification.md").write_text("# Verification\n", encoding="utf-8")
    (skill / "workflow.yaml").write_text(
        "id: demo\nstages:\n"
        "  - id: demo\n"
        "    reference: references/to-demo.md\n"
        "    verify:\n"
        "      guide: [references/guide.md, assets/verification.md]\n",
        encoding="utf-8",
    )
    return skill


def test_asset_referenced_in_verify_guide_passes(tmp_path: Path, monkeypatch) -> None:
    module = lint_module()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    skill = _skill(tmp_path)

    assert module.check_skill(skill) == []


def test_unreferenced_asset_is_reported(tmp_path: Path, monkeypatch) -> None:
    module = lint_module()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    skill = _skill(tmp_path)
    workflow = skill / "workflow.yaml"
    workflow.write_text(
        workflow.read_text(encoding="utf-8").replace(", assets/verification.md", ""),
        encoding="utf-8",
    )

    problems = module.check_skill(skill)

    assert any("no stage reference or verify guide mentions it" in p for p in problems)


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = SCRIPT.parents[2]
    monkeypatch.setenv("HOME", str(tmp_path))
    shutil.copytree(root / "rules", tmp_path / "rules")
    shutil.copy(root / "AGENTS.md", tmp_path)
    (tmp_path / "tools/lint").mkdir(parents=True)
    shutil.copy(SCRIPT, tmp_path / "tools/lint")
    _skill(tmp_path)
    (tmp_path / "README.md").write_text("`demo` rules/team/ai-engineering-rules.md\n")
    return tmp_path


def run_lint(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "tools/lint/check_rules.py"], cwd=root, text=True, capture_output=True
    )


def test_checkout_needs_no_imported_rules(checkout: Path) -> None:
    result = run_lint(checkout)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("replacement", ["", "- `rules/team`", "- `rules/../README.md`"])
def test_invalid_rule_declaration(checkout: Path, replacement: str) -> None:
    agents = checkout / "AGENTS.md"
    rule = "rules/tech/python/testing.md"
    original = agents.read_text()
    agents.write_text(original.replace(f"- `{rule}`", replacement))
    result = run_lint(checkout)
    assert result.returncode == 1
    assert "AGENTS.md" in result.stdout and rule in result.stdout
    if replacement:
        assert replacement in result.stdout
    agents.write_text(original)
    assert run_lint(checkout).returncode == 0


@pytest.mark.parametrize("defect", ["missing", "symlink", "invalid-utf8", "directory"])
def test_invalid_rule_target(checkout: Path, defect: str) -> None:
    rule = "rules/team/code-style.md"
    target = checkout / rule
    original = target.rename(checkout / "outside.md")
    if defect == "symlink":
        target.symlink_to(original)
    elif defect == "invalid-utf8":
        target.write_bytes(b"\xff")
    elif defect == "directory":
        target.mkdir()

    result = run_lint(checkout)
    assert result.returncode == 1
    assert rule in result.stdout
    assert "Traceback" not in result.stderr


def test_extra_reference_cannot_escape_rule_tree(checkout: Path) -> None:
    agents = checkout / "AGENTS.md"
    extra = "rules/team/../../README.md"
    agents.write_text(agents.read_text().replace("### Team Rules", f"### Team Rules\n- `{extra}`"))
    result = run_lint(checkout)
    assert result.returncode == 1
    assert "AGENTS.md:" in result.stdout and extra in result.stdout


def test_symlinked_rule_directory_is_rejected(checkout: Path) -> None:
    directory = checkout / "rules/tech/python"
    moved = directory.rename(checkout / "outside")
    directory.symlink_to(moved, target_is_directory=True)
    result = run_lint(checkout)
    assert result.returncode == 1
    assert "rules/tech/python" in result.stdout and "symlink" in result.stdout


def test_removing_both_rule_and_declaration_cannot_reduce_coverage(checkout: Path) -> None:
    rule = "rules/team/code-style.md"
    (checkout / rule).unlink()
    agents = checkout / "AGENTS.md"
    agents.write_text(agents.read_text().replace(f"- `{rule}`", ""))
    result = run_lint(checkout)
    assert result.returncode == 1
    assert rule in result.stdout
