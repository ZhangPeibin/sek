from __future__ import annotations

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI_TOOLKITS = ("PySide6", "PyQt")


def test_source_does_not_reference_gui_toolkit() -> None:
    for path in sorted((ROOT / "src" / "sek").rglob("*.py")):
        relative = path.relative_to(ROOT / "src" / "sek")
        text = path.read_text(encoding="utf-8")
        for toolkit in GUI_TOOLKITS:
            assert toolkit not in text, f"{relative} references {toolkit}"
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not name.startswith("PySide6") and not name.startswith("PyQt"), (
                    f"{relative} imports {name}"
                )


def test_pyproject_keeps_core_dependency_free_and_no_desktop_extra() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["dependencies"] == []
    optional = project.get("optional-dependencies", {})
    assert "desktop" not in optional
    assert set(optional) == {"dev"}
