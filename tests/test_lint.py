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
