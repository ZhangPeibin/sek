"""Read-only diagnostics. Only emit known labels and validated identifiers."""

from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import __version__, agents, cache, config, fs, importer, manifest, rules, skills, status
from .errors import SekError


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    exit_code: int = 0

    def add(self, name: str, state: str, detail: str = "", *, code: int = 0) -> None:
        self.checks.append(Check(name, state, detail))
        if code and not self.exit_code:
            self.exit_code = code

    def as_dict(self) -> dict:
        return asdict(self)


def _identifier(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+", value)) and value not in (".", "..")


def _commit(record: dict) -> str:
    commit = record.get("commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise SekError(3, "invalid commit")
    return commit


def _failure(error: Exception) -> str:
    if isinstance(error, OSError) or isinstance(error.__cause__, OSError):
        return "unreadable"
    return "invalid"


def _cache(report: Report, place: config.Paths) -> tuple[dict | None, rules.Catalog | None]:
    try:
        if not place.metadata.exists() or not place.cache.exists():
            report.add("cache", "missing", "run sek update", code=2)
            return None, None
        record = cache.require_install_cache(place)
        mandatory = place.cache / "rules/team/ai-engineering-rules.md"
        if not importer._checked_file(place.sek_dir, mandatory).is_file():
            report.add("cache", "invalid", "missing team/ai-engineering-rules.md", code=2)
            return None, None
        catalog = rules.load(place.cache)
        report.add("cache", "ok", _commit(record))
        return record, catalog
    except (SekError, OSError, ValueError, RecursionError) as exc:
        report.add("cache", _failure(exc), "check metadata, rules and release pin", code=2)
        return None, None


def _manifest(report: Report, project: Path) -> dict | None:
    try:
        record = manifest.load(importer._checked_file(project, project / ".sek/manifest.json"))
        if record is None:
            report.add("manifest", "missing", code=1)
            return None
        if record["rules_dir"] != ".sek/rules" or not all(
            _identifier(stack) for stack in record["stacks"]
        ):
            raise SekError(3, "invalid rules directory or stacks")
        managed_stacks = set()
        for rule in record["rules"]:
            if not rule.startswith(("team/", "tech/")) or not rule.endswith(".md"):
                raise SekError(3, "invalid rule")
            _validate_file(rule, record["hashes"][rule])
            if rule.startswith("tech/"):
                parts = rule.split("/")
                if len(parts) < 3:
                    raise SekError(3, "missing stack in rule path")
                managed_stacks.add(parts[1])
        if managed_stacks != set(record["stacks"]):
            report.add("manifest", "invalid", "stacks disagree with managed rules", code=3)
            return None
        report.add("manifest", "ok", _commit(record))
        return record
    except (SekError, OSError, ValueError, RecursionError) as exc:
        report.add("manifest", _failure(exc), code=3)
        return None


def _validate_file(relative: str, digest: str) -> None:
    if not all(_identifier(part) for part in relative.split("/")):
        raise SekError(3, "invalid file path")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise SekError(3, "invalid file hash")


def _files(report: Report, root: Path, base: Path, hashes: dict) -> None:
    for relative, expected in hashes.items():
        path = base / relative
        name = path.relative_to(root).as_posix()
        try:
            importer._checked_file(root, path)
            if not path.exists():
                report.add(name, "missing", code=3)
            elif fs.digest(path) != expected:
                report.add(name, "modified", code=3)
        except (OSError, SekError) as exc:
            report.add(name, _failure(exc), code=3)


def _sorted_references(block: str) -> list[str]:
    lines = block.splitlines()
    prefix = "- `.sek/rules/tech/"
    references = iter(sorted(line for line in lines if line.startswith(prefix)))
    return [next(references) if line.startswith(prefix) else line for line in lines]


def _block(report: Report, project: Path, record: dict | None) -> None:
    try:
        path = importer._checked_file(project, project / "AGENTS.md")
        if not path.exists():
            report.add("AGENTS.md", "missing", code=3)
            return
        text = path.read_text(encoding="utf-8")
        if text.count(agents.START) != 1 or text.count(agents.END) != 1:
            report.add("AGENTS.md", "invalid", "missing or duplicate markers", code=3)
            return
        start = text.index(agents.START)
        end = text.index(agents.END)
        if end < start:
            report.add("AGENTS.md", "invalid", "reversed markers", code=3)
        elif record is None:
            report.add("AGENTS.md", "unknown", "manifest unavailable")
        else:
            block = text[start:end + len(agents.END)]
            # The manifest sorts rules, while installation follows --stack order.
            expected = agents._block(record["rules_dir"], record["rules"])
            if _sorted_references(block) != _sorted_references(expected):
                report.add("AGENTS.md", "modified", "managed block", code=3)
            else:
                report.add("AGENTS.md", "ok")
    except (OSError, SekError, UnicodeError) as exc:
        report.add("AGENTS.md", _failure(exc), code=3)


def _project(report: Report, project: Path, catalog: rules.Catalog | None) -> dict | None:
    record = _manifest(report, project)
    _block(report, project, record)
    if record is None:
        report.add("rules", "unknown", "manifest unavailable")
        report.add("stacks", "unknown", "manifest unavailable")
        return None
    before = len(report.checks)
    hashes = {rule: record["hashes"][rule] for rule in record["rules"]}
    _files(report, project, project / ".sek/rules", hashes)
    report.add("rules", "ok" if len(report.checks) == before else "failed")
    stacks = record["stacks"]
    selected = ", ".join(stacks) or "team only"
    if catalog is None:
        report.add("stacks", "unknown", f"{selected} (cache unavailable)")
    elif set(stacks) - catalog.tech.keys():
        report.add("stacks", "invalid", selected, code=3)
    else:
        report.add("stacks", "ok", selected)
    return record


def _skill(report: Report, home: Path, name: str, entry: dict) -> None:
    if not _identifier(name) or not isinstance(entry, dict):
        raise SekError(3, "invalid skill")
    files = entry.get("files")
    links = entry.get("links")
    if not isinstance(files, dict) or "SKILL.md" not in files or not isinstance(links, list):
        raise SekError(3, "invalid skill files or links")
    for relative, digest in files.items():
        _validate_file(relative, digest)
    base = home / skills.CANONICAL / name
    _files(report, home, base, files)
    if not base.is_symlink() and set(skills._files(base)) - files.keys():
        report.add(base.relative_to(home).as_posix(), "modified", "unrecorded files", code=3)
    for link in links:
        agent = link.get("agent") if isinstance(link, dict) else None
        if not isinstance(agent, str) or agent not in skills.HOSTS:
            raise SekError(3, "invalid skill agent")
        path = home / skills.HOSTS[agent] / "skills" / name
        label = path.relative_to(home).as_posix()
        target = os.path.relpath(base, path.parent)
        if link.get("path") != label or link.get("target") != target:
            raise SekError(3, "invalid skill link")
        if link.get("mode") == "symlink":
            if not path.is_symlink() or os.readlink(path) != target:
                report.add(label, "invalid", "missing or changed link", code=3)
        elif link.get("mode") == "copy" and link.get("files") == files:
            _files(report, home, path, files)
        else:
            raise SekError(3, "invalid skill link mode or hashes")


def _skills(report: Report, place: config.Paths) -> tuple[dict | None, bool]:
    try:
        if not place.skills_state.exists():
            report.add("skills", "missing", code=1)
            return None, False
        record = skills._load_state(place.skills_state)
        entries = record.get("skills")
        if (
            type(record.get("schema_version")) is not int
            or record["schema_version"] != skills.SCHEMA_VERSION
            or not isinstance(entries, dict)
            or not entries
        ):
            raise SekError(3, "invalid skills state")
        commit = _commit(record)
        before = len(report.checks)
        verified_plan_it = False
        for name, entry in entries.items():
            previous = len(report.checks)
            _skill(report, Path.home(), name, entry)
            if name == status.SKILL_NAME:
                verified_plan_it = len(report.checks) == previous
        report.add("skills", "ok" if len(report.checks) == before else "failed", commit)
        return record, verified_plan_it
    except (SekError, OSError, ValueError, RecursionError) as exc:
        report.add("skills", _failure(exc), code=3)
        return None, False


def _planning(report: Report, project: Path, verified_plan_it: bool, valid_cache: bool) -> None:
    try:
        planning = project / status.PLANNING
        if not planning.exists() or not any(path.is_dir() for path in planning.iterdir()):
            report.add("planning", "empty", "no workspaces found")
            return
        # Do not execute a damaged or unrecorded installed skill during diagnosis.
        canonical = Path.home() / skills.CANONICAL / status.SKILL_NAME
        script = status.find_script()
        if not verified_plan_it and script.is_relative_to(canonical):
            report.add("planning", "unknown", "cannot verify installed plan-it", code=3)
            return
        if script.is_relative_to(config.paths().cache):
            if not valid_cache:
                report.add("planning", "unknown", "cannot verify cached plan-it", code=2)
                return
            importer._checked_file(Path.home(), script)
        workspaces = status._run(script, planning)["workspaces"]
        if not workspaces:
            report.add("planning", "empty", "no workspaces found")
        for item in workspaces:
            slug = item["slug"] if _identifier(item["slug"]) else "[redacted]"
            published = item.get("published") or {}
            bad = (
                not isinstance(published, dict)
                or published.get("problems")
                or item.get("status") not in ("done", "in-progress")
                or item.get("problems")
                or (item.get("implementation") or {}).get("problems")
            )
            if bad:
                report.add(f"planning/{slug}", "invalid", "workspace state", code=3)
            else:
                report.add(f"planning/{slug}", "ok", item["status"])
    except (OSError, ValueError, SekError, RecursionError) as exc:
        code = exc.code if isinstance(exc, SekError) else 1
        report.add("planning", "unreadable" if code == 1 else "invalid", code=code)


def collect(project: Path) -> Report:
    report = Report()
    place = config.paths()
    try:
        release = config.pinned_release(place)
        report.add("cli", "ok", f"v{__version__} ({release or 'unpinned'})")
    except SekError as exc:
        report.add("cli", _failure(exc), f"v{__version__} release pin", code=1)
    cached, catalog = _cache(report, place)
    imported = _project(report, project, catalog)
    installed, verified_plan_it = _skills(report, place)
    for name, left, right in (
        ("cache vs rules", cached, imported),
        ("cache vs skills", cached, installed),
        ("rules vs skills", imported, installed),
    ):
        if left is None or right is None:
            report.add(name, "unknown", "record unavailable")
        elif left["commit"] != right["commit"]:
            report.add(name, "mismatch", "commit", code=3)
        elif "ref" in right and left["ref"] != right["ref"]:
            report.add(name, "mismatch", "ref", code=3)
        else:
            report.add(name, "ok")
    _planning(report, project, verified_plan_it, valid_cache=cached is not None)
    return report
