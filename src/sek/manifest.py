from __future__ import annotations

import json
from pathlib import Path

from .errors import SekError
from .fs import atomic_write

SCHEMA_VERSION = 1


def _invalid(path: Path, detail: str) -> SekError:
    return SekError(3, f"invalid manifest {path}: {detail}")


def _optional_files(data: dict, list_key: str, hash_key: str, path: Path) -> None:
    files = data.get(list_key)
    hashes = data.get(hash_key)
    if files is None and hashes is None:
        return
    if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
        raise _invalid(path, f"{list_key} must be a list of strings")
    if not isinstance(hashes, dict):
        raise _invalid(path, f"{hash_key} must be an object")
    for item in files:
        if not isinstance(hashes.get(item), str) or not hashes[item]:
            raise _invalid(path, f"missing hash for {item}")


def load(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _invalid(path, f"unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise _invalid(path, "root must be an object")
    version = data.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise _invalid(path, f"unsupported schema_version {version}")
    for key in ("source", "ref", "commit", "imported_at", "rules_dir"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise _invalid(path, f"{key} must be a non-empty string")
    for key in ("workflows_dir", "skills_dir"):
        value = data.get(key)
        if value is not None and (not isinstance(value, str) or not value):
            raise _invalid(path, f"{key} must be a non-empty string when present")
    if not isinstance(data.get("stacks"), list) or not all(
        isinstance(item, str) for item in data["stacks"]
    ):
        raise _invalid(path, "stacks must be a list of strings")
    rules = data.get("rules")
    if not isinstance(rules, list) or not all(isinstance(item, str) for item in rules):
        raise _invalid(path, "rules must be a list of strings")
    hashes = data.get("hashes")
    if not isinstance(hashes, dict):
        raise _invalid(path, "hashes must be an object")
    for rule in rules:
        if not isinstance(hashes.get(rule), str) or not hashes[rule]:
            raise _invalid(path, f"missing hash for {rule}")
    _optional_files(data, "workflows", "workflow_hashes", path)
    _optional_files(data, "skills", "skill_hashes", path)
    return data


def render(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def write(path: Path, data: dict) -> None:
    atomic_write(path, render(data))
