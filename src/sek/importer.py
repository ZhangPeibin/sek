from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import agents, cache, config, detect, fs, manifest, rules
from .errors import SekError

WORKFLOWS_DIR = ".sek/workflows"
SKILLS_DIR = ".sek/skills"


@dataclass(frozen=True)
class Result:
    commit: str
    stacks: list[str]
    rules: list[str]
    workflows: list[str]
    skills: list[str]


@dataclass(frozen=True)
class Family:
    name: str
    files: list[str]
    source_root: Path
    dest_root: Path
    old_files: set[str]
    old_hashes: dict[str, str]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _files_under(root: Path) -> list[str]:
    if not root.is_dir():
        return []
    return sorted(
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    )


def _check_target(family: Family, relative: str, dest: Path) -> None:
    if not dest.exists():
        return
    if not dest.is_file():
        raise SekError(3, f"refusing to overwrite a non-file at {dest}")
    if relative not in family.old_files:
        raise SekError(3, f"refusing to overwrite an unmanaged file: {dest}")
    previous = family.old_hashes.get(relative)
    if not previous:
        raise SekError(3, f"cannot verify the previous hash for {dest}")
    if fs.digest(dest) != previous:
        raise SekError(3, f"locally modified managed file: {dest}")


def _prepare(family: Family) -> dict[str, Path]:
    sources: dict[str, Path] = {}
    for relative in family.files:
        rel = fs.safe_relative(relative)
        raw_source = family.source_root / rel
        if raw_source.is_symlink():
            raise SekError(3, f"refusing symlink in {family.name} source: {relative}")
        source = fs.ensure_inside(family.source_root, raw_source, f"{family.name} source")
        if not source.is_file():
            raise SekError(1, f"missing {family.name} file in cache: {relative}")
        raw_dest = family.dest_root / rel
        if raw_dest.is_symlink():
            raise SekError(3, f"refusing symlink at {raw_dest}")
        dest = fs.ensure_inside(family.dest_root, raw_dest, "destination")
        _check_target(family, relative, dest)
        sources[relative] = source
    return sources


def _install(family: Family, stage: Path, hashes: dict[str, str]) -> None:
    if not hashes:
        return
    family.dest_root.mkdir(parents=True, exist_ok=True)
    for relative in sorted(hashes):
        rel = fs.safe_relative(relative)
        dest = family.dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(stage / family.name / rel, dest)


def _remove_stale(family: Family, keep: set[str]) -> None:
    for relative in sorted(family.old_files - keep):
        rel = fs.safe_relative(relative)
        raw_dest = family.dest_root / rel
        if raw_dest.is_symlink():
            raise SekError(3, f"refusing symlink at {raw_dest}")
        dest = fs.ensure_inside(family.dest_root, raw_dest, "destination")
        if not dest.exists():
            continue
        if fs.digest(dest) != family.old_hashes.get(relative):
            raise SekError(3, f"locally modified managed file: {dest}")
        dest.unlink()
        parent = dest.parent
        boundary = family.dest_root.resolve()
        while parent != boundary and parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent


def _family(
    name: str,
    root: Path,
    dest_root: Path,
    old: dict | None,
    list_key: str,
    hash_key: str,
) -> Family:
    old_files = set(old.get(list_key, [])) if old else set()
    old_hashes = old.get(hash_key, {}) if old else {}
    return Family(name, _files_under(root), root, dest_root, old_files, old_hashes)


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
    workflows_root = place.cache / "workflows"
    skills_root = place.cache / "skills"
    manifest_path = project / ".sek" / "manifest.json"
    old = manifest.load(manifest_path)

    families: list[Family] = [
        Family(
            "rules",
            selected,
            place.cache / "rules",
            rules_dir,
            set(old["rules"]) if old else set(),
            old.get("hashes", {}) if old else {},
        )
    ]
    workflows = _family(
        "workflows",
        workflows_root,
        project / WORKFLOWS_DIR,
        old,
        "workflows",
        "workflow_hashes",
    )
    skills = _family(
        "skills",
        skills_root,
        project / SKILLS_DIR,
        old,
        "skills",
        "skill_hashes",
    )
    families.extend((workflows, skills))

    sources = {family.name: _prepare(family) for family in families}

    (project / ".sek").mkdir(parents=True, exist_ok=True)

    agents_path = project / "AGENTS.md"
    agents_content = agents.plan(
        agents_path,
        ".sek/rules",
        selected,
        workflows_dir=WORKFLOWS_DIR,
        workflows=workflows.files,
        skills_dir=SKILLS_DIR,
        skills=skills.files,
    )

    stage = Path(tempfile.mkdtemp(dir=project / ".sek", prefix=".stage-"))
    hashes: dict[str, dict[str, str]] = {}
    try:
        for family in families:
            family_hashes: dict[str, str] = {}
            for relative, source in sources[family.name].items():
                rel = fs.safe_relative(relative)
                target = stage / family.name / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                family_hashes[relative] = fs.digest(target)
            hashes[family.name] = family_hashes

        ordered_rules = sorted(hashes["rules"])
        ordered_stacks = sorted(chosen)
        imported_at = _now()

        record: dict = {
            "schema_version": manifest.SCHEMA_VERSION,
            "source": fs.redact_url(metadata.get("source", "")),
            "ref": metadata.get("ref", ""),
            "commit": commit,
            "imported_at": imported_at,
            "stacks": ordered_stacks,
            "rules_dir": ".sek/rules",
            "rules": ordered_rules,
            "hashes": hashes["rules"],
            "workflows_dir": WORKFLOWS_DIR,
            "workflows": sorted(workflows.files),
            "workflow_hashes": hashes["workflows"],
            "skills_dir": SKILLS_DIR,
            "skills": sorted(skills.files),
            "skill_hashes": hashes["skills"],
        }

        comparable = (
            "source",
            "ref",
            "commit",
            "stacks",
            "rules",
            "hashes",
            "workflows",
            "workflow_hashes",
            "skills",
            "skill_hashes",
        )
        if old and all(old.get(key) == record[key] for key in comparable):
            record["imported_at"] = old.get("imported_at", imported_at)

        for family in families:
            _install(family, stage, hashes[family.name])
            _remove_stale(family, set(hashes[family.name]))

        manifest.write(manifest_path, record)
        agents.write(agents_path, agents_content)
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    return Result(
        commit=commit,
        stacks=ordered_stacks,
        rules=ordered_rules,
        workflows=record["workflows"],
        skills=record["skills"],
    )
