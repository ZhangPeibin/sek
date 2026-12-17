from __future__ import annotations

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


def test_pyproject_keeps_desktop_optional() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["dependencies"] == []
    desktop = project["optional-dependencies"]["desktop"]
    assert len(desktop) == 1
    assert desktop[0].startswith("PySide6")
