from __future__ import annotations

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI_TOOLKITS = ("PySide6", "PyQt")


def test_core_does_not_reference_gui_toolkit() -> None:
    for path in sorted((ROOT / "src" / "sek").rglob("*.py")):
        relative = path.relative_to(ROOT / "src" / "sek")
        if relative.parts[0] == "desktop":
            continue
        text = path.read_text(encoding="utf-8")
        for toolkit in GUI_TOOLKITS:
            assert toolkit not in text, f"{relative} references {toolkit}"


def test_only_desktop_app_imports_gui_toolkit() -> None:
    for path in sorted((ROOT / "src" / "sek" / "desktop").rglob("*.py")):
        if path.name == "app.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not name.startswith("PySide6") and not name.startswith("PyQt"), (
                    f"{path.relative_to(ROOT)} imports {name}"
                )


def test_pyproject_keeps_desktop_optional() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["dependencies"] == []
    desktop = project["optional-dependencies"]["desktop"]
    assert len(desktop) == 1
    assert desktop[0].startswith("PySide6")
