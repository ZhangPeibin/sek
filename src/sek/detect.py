from __future__ import annotations

import json
from pathlib import Path


def _has_react(package: Path) -> bool:
    try:
        data = json.loads(package.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    for section in ("dependencies", "devDependencies"):
        values = data.get(section)
        if isinstance(values, dict) and "react" in values:
            return True
    return False


def detect(project: Path) -> list[str]:
    stacks: list[str] = []
    if (project / "go.mod").is_file():
        stacks.append("go")
    if (project / "Cargo.toml").is_file():
        stacks.append("rust")
    if any((project / name).is_file() for name in ("pyproject.toml", "requirements.txt", "Pipfile")):
        stacks.append("python")
    if (project / "pubspec.yaml").is_file():
        stacks.append("flutter")
    package = project / "package.json"
    if package.is_file() and _has_react(package):
        stacks.append("react")
    return stacks
