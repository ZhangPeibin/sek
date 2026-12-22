from __future__ import annotations

import tomllib
from pathlib import Path

import yaml

from sek import __version__

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"


def test_release_workflow_runs_on_version_tags() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["on"]["push"]["tags"] == ["v*"]
    assert workflow["permissions"]["contents"] == "write"


def test_release_workflow_checks_tests_builds_and_publishes() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "src/sek/__init__.py" in text
    assert "pyproject.toml" in text
    assert "uv run pytest" in text
    assert "uv build" in text
    assert "gh release create" in text
    assert "dist/*" in text


def test_pyproject_and_package_versions_match() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == __version__
