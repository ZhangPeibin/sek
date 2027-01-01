from __future__ import annotations

import json
import os
import shutil
import tempfile
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from . import fs, git
from .config import Config, Paths, pinned_release
from .errors import SekError


def read_metadata(place: Paths) -> dict:
    if not place.metadata.exists():
        raise SekError(2, "rules cache not found. Run `sek update` first.")
    try:
        data = json.loads(place.metadata.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SekError(2, f"rules cache metadata is unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise SekError(2, f"rules cache metadata is invalid: {place.metadata}")
    for key in ("source", "ref", "commit"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise SekError(2, f"rules cache metadata is invalid: missing {key} in {place.metadata}")
    return data


def require_cache(place: Paths) -> dict:
    metadata = read_metadata(place)
    if not place.cache.is_dir():
        raise SekError(2, "rules cache not found. Run `sek update` first.")
    return metadata


def require_install_cache(place: Paths) -> dict:
    metadata = require_cache(place)
    release = pinned_release(place)
    if release is None:
        return metadata
    message = f"cache does not match pinned release {release}. Run `sek update` first."
    if metadata["ref"] != release or metadata.get("verified_release") != release:
        raise SekError(2, message)
    try:
        head = git.run(["rev-parse", "HEAD"], cwd=place.cache)
    except SekError as exc:
        raise SekError(2, f"cannot verify cache for {release}: {exc.message}") from exc
    if head != metadata["commit"]:
        raise SekError(2, message)
    return metadata


def _validate_layout(root: Path) -> None:
    base = root / "rules"
    for name in ("team", "tech"):
        if not (base / name).is_dir():
            raise SekError(1, f"rules repository is missing rules/{name}/ at its root")


def _clone_release(repo: str, tag: str, checkout: Path) -> str:
    try:
        commit = git.clone_ref(repo, f"refs/tags/{tag}", checkout)
    except SekError as exc:
        raise SekError(1, f"cannot fetch pinned release {tag}: {exc.message}") from exc
    package = checkout / "pyproject.toml"
    if package.is_symlink() or not package.is_file():
        raise SekError(1, f"release {tag} requires a regular pyproject.toml")
    try:
        project = tomllib.loads(package.read_text(encoding="utf-8")).get("project")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise SekError(1, f"invalid pyproject.toml for release {tag}") from exc
    if not isinstance(project, dict) or project.get("version") != tag.removeprefix("v"):
        raise SekError(1, f"pyproject.toml project.version conflicts with release {tag}")
    return commit


def update(config: Config, place: Paths) -> str:
    place.sek_dir.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(dir=place.sek_dir, prefix=".update-"))
    checkout = workspace / "repo"
    backup = workspace / "previous"
    try:
        if config.release:
            commit = _clone_release(config.rules_repo, config.release, checkout)
        else:
            commit = git.clone_ref(config.rules_repo, config.rules_ref, checkout)
        _validate_layout(checkout)
        metadata = {
            "source": fs.redact_url(config.rules_repo),
            "ref": config.rules_ref,
            "commit": commit,
            "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        if config.release:
            # A branch with the same name can populate ref without verifying the tag.
            metadata["verified_release"] = config.release
        staged_metadata = workspace / "metadata.json"
        staged_metadata.write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        old_metadata = place.metadata.read_bytes() if place.metadata.exists() else None
        if place.cache.exists():
            os.replace(place.cache, backup)
        try:
            os.replace(checkout, place.cache)
            os.replace(staged_metadata, place.metadata)
        except BaseException:
            if place.cache.exists():
                shutil.rmtree(place.cache, ignore_errors=True)
            if backup.exists():
                os.replace(backup, place.cache)
            if old_metadata is not None:
                place.metadata.write_bytes(old_metadata)
            else:
                place.metadata.unlink(missing_ok=True)
            raise
        return commit
    finally:
        shutil.rmtree(workspace, ignore_errors=True)
