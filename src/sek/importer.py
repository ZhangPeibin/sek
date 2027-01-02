from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

from . import agents, cache, config, detect, fs, manifest, rules
from .errors import SekError


@dataclass(frozen=True)
class Result:
    commit: str
    stacks: list[str]
    rules: list[str]
    cleaned: list[str]
    changes: tuple[tuple[str, Path], ...] = ()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _check_target(rule: str, dest: Path, old_rules: set[str], old_hashes: dict[str, str]) -> None:
    if not dest.exists():
        return
    if rule not in old_rules:
        raise SekError(3, f"refusing to overwrite an unmanaged file: {dest}")
    previous = old_hashes.get(rule)
    if not previous:
        raise SekError(3, f"cannot verify the previous hash for {dest}")
    if fs.digest(dest) != previous:
        raise SekError(3, f"locally modified managed file: {dest}")


def _check_components(root: Path, path: Path) -> None:
    current = root
    for part in path.relative_to(root).parts:
        current /= part
        if current.is_symlink():
            raise SekError(3, f"refusing symlink at {current}")
        if current != path and current.exists() and not current.is_dir():
            raise SekError(3, f"expected directory at {current}")


def _checked_file(root: Path, path: Path) -> Path:
    _check_components(root, path)
    if path.exists() and not path.is_file():
        raise SekError(3, f"refusing non-file at {path}")
    return fs.ensure_inside(root, path, "destination")


@dataclass(frozen=True)
class _Removal:
    path: Path
    keep_dir: Path


def _plan_legacy(project: Path, old: dict) -> tuple[list[_Removal], list[str]]:
    removals: list[_Removal] = []
    cleaned: list[str] = []
    for dir_key, list_key, hash_key in (
        ("workflows_dir", "workflows", "workflow_hashes"),
        ("skills_dir", "skills", "skill_hashes"),
    ):
        relative_dir = old.get(dir_key)
        files = old.get(list_key) or []
        hashes = old.get(hash_key) or {}
        if not isinstance(relative_dir, str) or not relative_dir or not files:
            continue
        base = project / fs.safe_relative(relative_dir)
        if base == project:
            raise SekError(3, f"invalid legacy directory: {relative_dir}")
        for relative in files:
            dest = _checked_file(project, base / fs.safe_relative(relative))
            if dest.exists() and fs.digest(dest) != hashes.get(relative):
                raise SekError(3, f"locally modified legacy managed file: {dest}")
            removals.append(_Removal(dest, base.parent.resolve()))
        cleaned.append(relative_dir)
    return removals, cleaned


class _Recovery:
    def __init__(self, project: Path, backups: Path) -> None:
        self.project = project
        self.backups = backups
        self.undo: list[tuple[Path, Callable[[], None]]] = []

    def save(self, path: Path) -> None:
        _checked_file(self.project, path)
        if path.exists():
            backup = self.backups / str(len(self.undo))
            shutil.copy2(path, backup)
            self.undo.append((path, partial(os.replace, backup, path)))
        else:
            self.undo.append((path, partial(path.unlink, missing_ok=True)))

    def mkdir(self, path: Path) -> None:
        if path.exists():
            return
        self.mkdir(path.parent)
        path.mkdir()
        self.undo.append((path, path.rmdir))

    def remove(self, removal: _Removal) -> None:
        self.save(removal.path)
        removal.path.unlink(missing_ok=True)
        parent = removal.path.parent
        while parent != removal.keep_dir and parent.exists() and not any(parent.iterdir()):
            mode = parent.stat().st_mode
            parent.rmdir()
            self.undo.append((parent, partial(parent.mkdir, mode=mode)))
            parent = parent.parent

    def restore(self) -> list[str]:
        failed = []
        for path, undo in reversed(self.undo):
            try:
                _check_components(self.project, path)
                undo()
            except (OSError, SekError):
                failed.append(str(path.relative_to(self.project)))
        return failed


def run(project: Path, stacks: list[str], team_only: bool, *, dry_run: bool = False) -> Result:
    place = config.paths()
    metadata = cache.require_install_cache(place)
    commit = metadata.get("commit")
    if not isinstance(commit, str) or not commit:
        raise SekError(2, "rules cache metadata has no commit. Run `sek update` again.")

    catalog = rules.load(place.cache)
    if team_only:
        stacks = []
    elif not stacks:
        stacks = detect.detect(project)
    selected, chosen = rules.select(catalog, stacks, team_only)

    rules_dir = project / ".sek" / "rules"
    manifest_path = _checked_file(project, project / ".sek" / "manifest.json")
    old = manifest.load(manifest_path)
    removals, cleaned = _plan_legacy(project, old or {})

    old_rules = set(old["rules"]) if old else set()
    old_hashes = old.get("hashes", {}) if old else {}

    sources: dict[str, Path] = {}
    for rule in selected:
        rel = fs.safe_relative(rule)
        source = _checked_file(place.cache, place.cache / "rules" / rel)
        if not source.is_file():
            raise SekError(1, f"missing rule file in cache: {rule}")
        dest = _checked_file(project, rules_dir / rel)
        _check_target(rule, dest, old_rules, old_hashes)
        sources[rule] = source

    for rule in sorted(old_rules - set(selected)):
        dest = _checked_file(project, rules_dir / fs.safe_relative(rule))
        _check_target(rule, dest, old_rules, old_hashes)
        if dest.exists():
            removals.append(_Removal(dest, rules_dir.resolve()))

    agents_path = _checked_file(project, project / "AGENTS.md")
    agents_content = agents.plan(agents_path, ".sek/rules", selected)

    hashes = {rule: fs.digest(source) for rule, source in sources.items()}
    ordered_rules = sorted(hashes)
    ordered_stacks = sorted(chosen)
    # Older caches can contain the original URL, including credentials.
    source_url = fs.redact_url(metadata["source"])
    imported_at = _now()
    if old and all(
        old.get(key) == value
        for key, value in (
            ("source", source_url),
            ("ref", metadata.get("ref")),
            ("commit", commit),
            ("stacks", ordered_stacks),
            ("rules", ordered_rules),
            ("hashes", hashes),
        )
    ):
        imported_at = old.get("imported_at", imported_at)

    record = {
        "schema_version": manifest.SCHEMA_VERSION,
        "source": source_url,
        "ref": metadata.get("ref", ""),
        "commit": commit,
        "imported_at": imported_at,
        "stacks": ordered_stacks,
        "rules_dir": ".sek/rules",
        "rules": ordered_rules,
        "hashes": hashes,
    }

    if dry_run:
        changes = []
        for rule in ordered_rules:
            dest = rules_dir / rule
            if not dest.exists():
                changes.append(("Add", dest.relative_to(project)))
            elif hashes[rule] != old_hashes.get(rule):
                changes.append(("Update", dest.relative_to(project)))
        for removal in removals:
            if removal.path.exists():
                changes.append(("Delete", removal.path.relative_to(project)))
        for path, content in (
            (manifest_path, manifest.render(record)),
            (agents_path, agents_content),
        ):
            if not path.exists():
                changes.append(("Add", path.relative_to(project)))
            elif path.read_bytes() != content.encode("utf-8"):
                changes.append(("Update", path.relative_to(project)))
        return Result(commit, ordered_stacks, ordered_rules, cleaned, tuple(changes))

    sek = project / ".sek"
    stage = Path(tempfile.mkdtemp(dir=sek if sek.exists() else project, prefix=".stage-"))
    recovery = _Recovery(project, stage / "backups")
    try:
        for rule, source in sources.items():
            target = stage / "files" / fs.safe_relative(rule)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if fs.digest(target) != hashes[rule]:
                raise SekError(1, f"rule changed during install: {rule}")

        recovery.backups.mkdir()
        for removal in removals:
            recovery.remove(removal)

        for rule in ordered_rules:
            rel = fs.safe_relative(rule)
            dest = rules_dir / rel
            recovery.mkdir(dest.parent)
            recovery.save(dest)
            os.replace(stage / "files" / rel, dest)

        recovery.mkdir(sek)
        recovery.save(manifest_path)
        manifest.write(manifest_path, record)
        recovery.save(agents_path)
        agents.write(agents_path, agents_content)
    except (OSError, SekError, UnicodeError, KeyboardInterrupt) as exc:
        failed = recovery.restore()
        if failed:
            detail = ", ".join(failed)
            raise SekError(1, f"{exc}. Rollback incomplete, not restored: {detail}") from exc
        if isinstance(exc, UnicodeError):
            raise SekError(1, "cannot encode project instructions as UTF-8") from exc
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    return Result(
        commit=commit,
        stacks=ordered_stacks,
        rules=ordered_rules,
        cleaned=cleaned,
    )
