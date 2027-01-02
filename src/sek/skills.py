from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import cache, config, fs
from .errors import SekError

SCHEMA_VERSION = 1
CANONICAL = Path(".agents") / "skills"

HOSTS = {
    "claude-code": ".claude",
    "codex": ".codex",
    "opencode": ".config/opencode",
    "cursor": ".cursor",
}


@dataclass(frozen=True)
class Result:
    commit: str
    skills: list[str]
    links: list[dict]
    replaced: list[str] = field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _frontmatter(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SekError(1, f"cannot read {path}: {exc}") from exc
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return {}


def _files(root: Path) -> list[str]:
    """List skill files, ignoring Python bytecode caches created by scripts."""
    files: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if "__pycache__" in relative.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        files.append(relative.as_posix())
    return sorted(files)


def select_agents(raw: str | None, home: Path) -> list[str]:
    if not raw:
        return sorted(name for name, root in HOSTS.items() if (home / root).is_dir())
    if raw.strip() == "all":
        return sorted(HOSTS)
    names = [part.strip() for part in raw.split(",") if part.strip()]
    unknown = [name for name in names if name not in HOSTS]
    if unknown:
        raise SekError(1, f"unknown agent {unknown[0]}: expected one of {sorted(HOSTS)} or all")
    return sorted(set(names))


def _state_path() -> Path:
    return config.paths().skills_state


def _load_state(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SekError(3, f"invalid skills state {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SekError(3, f"invalid skills state {path}: root must be an object")
    return data


def _check_canonical(dest: Path, old: dict | None) -> None:
    if not dest.exists() and not dest.is_symlink():
        return
    if dest.is_symlink() or not dest.is_dir():
        raise SekError(3, f"refusing to replace a non-directory at {dest}")
    files = old.get("files", {}) if old else {}
    if not files:
        raise SekError(3, f"refusing to overwrite an unmanaged directory: {dest}")
    present = _files(dest)
    if present != sorted(files):
        raise SekError(3, f"unmanaged files in {dest}")
    for relative, digest in files.items():
        if fs.digest(dest / relative) != digest:
            raise SekError(3, f"locally modified skill file: {dest / relative}")


def _check_link(link: Path, target: str, old_link: dict | None) -> None:
    if not link.exists() and not link.is_symlink():
        return
    if link.is_symlink():
        current = os.readlink(link)
        if current == target:
            return
        raise SekError(3, f"refusing to replace a symlink at {link} pointing to {current}")
    if not link.is_dir():
        raise SekError(3, f"refusing to replace a non-directory at {link}")
    if old_link is None or old_link.get("mode") != "copy":
        raise SekError(3, f"refusing to overwrite an unmanaged directory: {link}")
    files = old_link.get("files", {})
    if not files:
        raise SekError(3, f"cannot verify the previous copy at {link}")
    if _files(link) != sorted(files):
        raise SekError(3, f"unmanaged files in {link}")
    for relative, digest in files.items():
        if fs.digest(link / relative) != digest:
            raise SekError(3, f"locally modified skill copy: {link / relative}")


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def install(agent_selection: str | None, copy: bool, force: bool = False) -> Result:
    place = config.paths()
    metadata = cache.require_install_cache(place)
    commit = metadata.get("commit")
    if not isinstance(commit, str) or not commit:
        raise SekError(2, "rules cache metadata has no commit. Run `sek update` again.")
    home = Path.home()
    selected = select_agents(agent_selection, home)

    roots = sorted(
        path
        for path in (place.cache / "skills").glob("*")
        if path.is_dir() and (path / "SKILL.md").is_file()
    )
    if not roots:
        raise SekError(2, "rules cache has no skills. Run `sek update` again.")

    state = _load_state(place.skills_state)
    old_skills = state.get("skills", {}) if isinstance(state.get("skills"), dict) else {}
    old_links = [
        link
        for entry in old_skills.values()
        for link in entry.get("links", [])
        if isinstance(link, dict)
    ]

    plan: list[dict] = []
    replaced: list[str] = []
    for root in roots:
        data = _frontmatter(root / "SKILL.md")
        name = data.get("name") or root.name
        if not data.get("description"):
            raise SekError(1, f"skill {root.name} has no description in SKILL.md")
        if not name or name in {".", ".."} or "/" in name or os.sep in name:
            raise SekError(1, f"skill {root.name} has an invalid name: {name}")

        sources: dict[str, Path] = {}
        for relative in _files(root):
            raw = root / fs.safe_relative(relative)
            if raw.is_symlink():
                raise SekError(3, f"refusing symlink in skill source: {raw}")
            sources[relative] = raw

        canonical = home / CANONICAL / name
        if force:
            if canonical.exists() or canonical.is_symlink():
                replaced.append(canonical.relative_to(home).as_posix())
        else:
            _check_canonical(canonical, old_skills.get(name))

        links: list[dict] = []
        for agent in selected:
            link = home / HOSTS[agent] / "skills" / name
            target = Path(os.path.relpath(canonical, link.parent)).as_posix()
            old_link = next(
                (
                    item
                    for item in old_links
                    if item.get("agent") == agent and item.get("path") == link.relative_to(home).as_posix()
                ),
                None,
            )
            if force:
                if link.exists() or link.is_symlink():
                    replaced.append(link.relative_to(home).as_posix())
            else:
                _check_link(link, target, old_link)
            links.append({"agent": agent, "path": link, "target": target})

        plan.append(
            {
                "name": name,
                "sources": sources,
                "canonical": canonical,
                "links": links,
            }
        )

    stage = Path(tempfile.mkdtemp(dir=place.sek_dir, prefix=".skills-"))
    record: dict[str, dict] = {}
    created: list[dict] = []
    try:
        for item in plan:
            name = item["name"]
            staged = stage / name
            hashes: dict[str, str] = {}
            for relative, source in item["sources"].items():
                destination = staged / fs.safe_relative(relative)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                hashes[relative] = fs.digest(destination)

            canonical = item["canonical"]
            canonical.parent.mkdir(parents=True, exist_ok=True)
            if canonical.exists() or canonical.is_symlink():
                _remove_path(canonical)
            os.replace(staged, canonical)

            link_records = []
            for link in item["links"]:
                path = link["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists() or path.is_symlink():
                    _remove_path(path)
                mode = "copy" if copy else "symlink"
                if copy:
                    shutil.copytree(canonical, path)
                else:
                    path.symlink_to(link["target"])
                link_record = {
                    "agent": link["agent"],
                    "path": path.relative_to(home).as_posix(),
                    "target": link["target"],
                    "mode": mode,
                }
                if copy:
                    link_record["files"] = hashes
                link_records.append(link_record)
                created.append(link_record)
            record[name] = {"files": hashes, "links": link_records}

        new_paths = {link["path"] for link in created}
        for link in old_links:
            relative = link.get("path")
            if not isinstance(relative, str) or relative in new_paths:
                continue
            path = home / relative
            if link.get("mode") == "copy":
                files = link.get("files", {})
                if path.exists():
                    if _files(path) != sorted(files):
                        raise SekError(3, f"unmanaged files in {path}")
                    for item, digest in files.items():
                        if fs.digest(path / item) != digest:
                            raise SekError(3, f"locally modified skill copy: {path / item}")
                    shutil.rmtree(path)
            elif path.is_symlink():
                if os.readlink(path) != link.get("target"):
                    raise SekError(3, f"refusing to remove a changed symlink at {path}")
                path.unlink()

        same = isinstance(state.get("skills"), dict) and all(
            old_skills.get(name, {}).get("files") == entry["files"]
            and old_skills.get(name, {}).get("links") == entry["links"]
            for name, entry in record.items()
        )
        config.paths().skills_state.parent.mkdir(parents=True, exist_ok=True)
        fs.atomic_write(
            config.paths().skills_state,
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "commit": commit,
                    "updated_at": state.get("updated_at") if same and state.get("updated_at") else _now(),
                    "skills": record,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
        )
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    return Result(commit=commit, skills=sorted(record), links=created, replaced=replaced)


@dataclass(frozen=True)
class Removed:
    skills: list[str]
    links: list[dict]
    state_removed: bool


def uninstall(force: bool = False) -> Removed:
    place = config.paths()
    state = _load_state(place.skills_state)
    skills = state.get("skills", {})
    if not isinstance(skills, dict) or not skills:
        return Removed([], [], False)
    home = Path.home()

    checked: list[tuple[str, dict, Path, list[tuple[Path, dict]]]] = []
    for name, entry in skills.items():
        if not isinstance(entry, dict):
            raise SekError(3, f"invalid skills state entry for {name}")
        canonical = home / CANONICAL / name
        if not force:
            _check_canonical(canonical, entry)
        links: list[tuple[Path, dict]] = []
        for link in entry.get("links", []):
            if not isinstance(link, dict) or not isinstance(link.get("path"), str):
                raise SekError(3, f"invalid link entry for {name}")
            path = home / link["path"]
            if not force:
                _check_link(path, link.get("target", ""), link)
            links.append((path, link))
        checked.append((name, entry, canonical, links))

    removed_links: list[dict] = []
    for name, entry, canonical, links in checked:
        if canonical.exists() or canonical.is_symlink():
            _remove_path(canonical)
        for path, link in links:
            if path.is_symlink() or path.exists():
                _remove_path(path)
                removed_links.append({"agent": link.get("agent"), "path": link["path"]})
            parent = path.parent
            if parent.name == "skills" and parent.exists() and not any(parent.iterdir()):
                parent.rmdir()

    place.skills_state.unlink(missing_ok=True)
    return Removed(sorted(skills), removed_links, True)


def reinstall(agent_selection: str | None, copy: bool, force: bool) -> tuple[Removed, Result]:
    cache.require_install_cache(config.paths())
    removed = uninstall(force=force)
    result = install(agent_selection, copy, force=force)
    return removed, result


def listing() -> list[dict]:
    state = _load_state(_state_path())
    skills = state.get("skills", {})
    if not isinstance(skills, dict):
        return []
    return [
        {"name": name, "files": entry.get("files", {}), "links": entry.get("links", [])}
        for name, entry in sorted(skills.items())
        if isinstance(entry, dict)
    ]
