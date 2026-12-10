from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import agents, cache, config, detect, fs, manifest, rules
from .errors import SekError


@dataclass(frozen=True)
class Result:
    commit: str
    stacks: list[str]
    rules: list[str]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _check_target(rule: str, dest: Path, old: dict | None) -> None:
    old_rules = set(old["rules"]) if old else set()
    old_hashes = old.get("hashes", {}) if old else {}
    if dest.exists():
        if not dest.is_file():
            raise SekError(3, f"refusing to overwrite a non-file at {dest}")
        if rule not in old_rules:
            raise SekError(3, f"refusing to overwrite an unmanaged file: {dest}")
        previous = old_hashes.get(rule)
        if not previous:
            raise SekError(3, f"cannot verify the previous hash for {dest}")
        if fs.digest(dest) != previous:
            raise SekError(3, f"locally modified managed file: {dest}")


def run(project: Path, stacks: list[str], team_only: bool) -> Result:
    place = config.paths()
    metadata = cache.require_cache(place)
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
    rules_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = project / ".sek" / "manifest.json"
    old = manifest.load(manifest_path)

    sources: dict[str, Path] = {}
    for rule in selected:
        rel = fs.safe_relative(rule)
        raw_source = place.cache / rel
        if raw_source.is_symlink():
            raise SekError(3, f"refusing symlink in rules source: {rule}")
        source = fs.ensure_inside(place.cache, raw_source, "rule source")
        if not source.is_file():
            raise SekError(1, f"missing rule file in cache: {rule}")
        raw_dest = rules_dir / rel
        if raw_dest.is_symlink():
            raise SekError(3, f"refusing symlink at {raw_dest}")
        dest = fs.ensure_inside(rules_dir, raw_dest, "destination")
        _check_target(rule, dest, old)
        sources[rule] = source

    agents_path = project / "AGENTS.md"
    agents_content = agents.plan(agents_path, ".sek/rules", selected)

    stage = Path(tempfile.mkdtemp(dir=project / ".sek", prefix=".stage-"))
    hashes: dict[str, str] = {}
    try:
        for rule, source in sources.items():
            target = stage / fs.safe_relative(rule)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            hashes[rule] = fs.digest(target)

        ordered_rules = sorted(hashes)
        ordered_stacks = sorted(chosen)
        imported_at = _now()
        if old and all(
            old.get(key) == value
            for key, value in (
                ("source", metadata.get("source")),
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
            "source": fs.redact_url(metadata.get("source", "")),
            "ref": metadata.get("ref", ""),
            "commit": commit,
            "imported_at": imported_at,
            "stacks": ordered_stacks,
            "rules_dir": ".sek/rules",
            "rules": ordered_rules,
            "hashes": hashes,
        }

        for rule in ordered_rules:
            rel = fs.safe_relative(rule)
            dest = rules_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(stage / rel, dest)

        old_rules = set(old["rules"]) if old else set()
        old_hashes = old.get("hashes", {}) if old else {}
        for rule in sorted(old_rules - set(ordered_rules)):
            rel = fs.safe_relative(rule)
            raw_dest = rules_dir / rel
            if raw_dest.is_symlink():
                raise SekError(3, f"refusing symlink at {raw_dest}")
            dest = fs.ensure_inside(rules_dir, raw_dest, "destination")
            if not dest.exists():
                continue
            if fs.digest(dest) != old_hashes.get(rule):
                raise SekError(3, f"locally modified managed file: {dest}")
            dest.unlink()
            parent = dest.parent
            boundary = rules_dir.resolve()
            while parent != boundary and parent.exists() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent

        manifest.write(manifest_path, record)
        agents.write(agents_path, agents_content)
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    return Result(commit=commit, stacks=ordered_stacks, rules=ordered_rules)
