"""Load a benchmark plugin and activate the skill under test.

A plugin is a directory with a ``plugin.toml`` manifest, a policy module that
builds a :class:`~kit.runner.Bench`, and a grader. The loader keeps the skill
under test tied to this working tree instead of the copy installed in the
user's agent directory.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .case import Case
from .runner import Bench

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
PLUGINS = Path(__file__).resolve().parents[1] / "plugins"


class PluginError(RuntimeError):
    pass


@dataclass(frozen=True)
class Plugin:
    id: str
    skill: str
    cases: Path
    make_bench: Callable[[Case], Bench]
    grade: Callable[[Path, Path, str], dict]
    adapter: str = "tui"
    sandbox: bool = True
    prepare: Callable[[Path, Case, str], None] | None = None


def _module(path: Path, name: str):
    if not path.is_file():
        raise PluginError(f"missing plugin module: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise PluginError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001 - report the plugin path
        raise PluginError(f"cannot execute {path}: {exc}") from exc
    return module


def _resolve(base: Path, spec: str):
    module_name, _, attr = spec.partition(":")
    if not module_name or not attr:
        raise PluginError(f"expected module:attribute, got {spec!r}")
    relative = Path(*module_name.split(".")).with_suffix(".py")
    name = f"_sek_bench_{base.name}_{module_name.replace('.', '_')}"
    module = _module(base / relative, name)
    try:
        return getattr(module, attr)
    except AttributeError as exc:
        raise PluginError(f"{spec!r} is not defined in {base / relative}") from exc


def discover(root: Path = PLUGINS) -> dict[str, Path]:
    return {
        path.parent.name: path.parent
        for path in sorted(root.glob("*/plugin.toml"))
        if path.is_file()
    }


def load_plugin(plugin_dir: Path) -> Plugin:
    manifest = plugin_dir / "plugin.toml"
    if not manifest.is_file():
        raise PluginError(f"missing {manifest}")
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise PluginError(f"{manifest}: invalid TOML: {exc}") from exc

    skill = data.get("skill")
    if not skill:
        raise PluginError(f"{manifest}: skill is required")
    if not re.fullmatch(r"[a-z0-9-]+", skill):
        raise PluginError(f"{manifest}: invalid skill id {skill!r}")
    if not (SKILLS / skill / "SKILL.md").is_file():
        raise PluginError(f"{manifest}: skills/{skill}/SKILL.md does not exist")

    cases = (plugin_dir / data.get("cases", "cases")).resolve()
    if not cases.is_dir():
        raise PluginError(f"{manifest}: cases directory {cases} does not exist")

    adapter = data.get("adapter", "tui")
    if adapter not in ("tui", "headless"):
        raise PluginError(f"{manifest}: adapter must be tui or headless")

    policy = data.get("policy", "bench:make_bench")
    grader = data.get("grader", "checks.grade:grade")
    prepare = data.get("prepare")

    return Plugin(
        id=data.get("id", plugin_dir.name),
        skill=skill,
        cases=cases,
        make_bench=_resolve(plugin_dir, policy),
        grade=_resolve(plugin_dir, grader),
        adapter=adapter,
        sandbox=bool(data.get("sandbox", True)),
        prepare=_resolve(plugin_dir, prepare) if prepare else None,
    )


def skill_marker(skill: str) -> str:
    return f"<!-- sek-bench: skill={skill} sha={skill_hash(skill)} -->"


def _without(
    rules: list[object], action: str, resource: str
) -> list[object]:
    return [
        rule
        for rule in rules
        if not (
            isinstance(rule, dict)
            and rule.get("action") == action
            and rule.get("resource") == resource
        )
    ]


def activate_skill(
    workspace: Path, skill: str, arm: str, *, sandbox: bool = True
) -> None:
    """Put the working tree's skill in the workspace, or hide it for OFF."""
    if arm not in ("on", "off"):
        raise PluginError(f"arm must be on or off, got {arm!r}")
    if not re.fullmatch(r"[a-z0-9-]+", skill):
        raise PluginError(f"invalid skill id {skill!r}")

    root = workspace.resolve()
    target = (root / ".opencode" / "skills" / skill).resolve()
    if root not in target.parents:
        raise PluginError(f"skill path escapes the workspace: {target}")

    if arm == "on":
        source = SKILLS / skill
        if not (source / "SKILL.md").is_file():
            raise PluginError(f"skills/{skill}/SKILL.md does not exist")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target, symlinks=True)
        skill_file = target / "SKILL.md"
        marker = skill_marker(skill)
        text = skill_file.read_text(encoding="utf-8")
        if marker not in text:
            skill_file.write_text(
                text + f"\n\n{marker}\n", encoding="utf-8"
            )
    elif target.exists():
        shutil.rmtree(target)

    config = workspace / "opencode.json"
    data: dict[str, object] = {}
    if config.is_file():
        try:
            loaded = json.loads(config.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            loaded = {}
        if isinstance(loaded, dict):
            data = loaded
    rules = data.get("permissions")
    if not isinstance(rules, list):
        rules = []
    rules = _without(rules, "skill", skill)
    rules.append(
        {
            "action": "skill",
            "resource": skill,
            "effect": "allow" if arm == "on" else "deny",
        }
    )
    if sandbox:
        for action in (
            "external_directory",
            "webfetch",
            "websearch",
            "bash",
            "shell",
        ):
            rules = _without(rules, action, "*")
            rules.append(
                {"action": action, "resource": "*", "effect": "deny"}
            )
    data["permissions"] = rules
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def skill_hash(skill: str) -> str:
    digest = hashlib.sha256()
    root = SKILLS / skill
    for path in sorted(root.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(path.read_bytes())
    return digest.hexdigest()


def skill_seen(report: str, skill: str) -> bool:
    """A proxy for whether the agent loaded the skill.

    The report usually names the skill or repeats its first heading. This is an
    indicator, not a gate.
    """
    if re.search(rf"\b{re.escape(skill)}\b", report):
        return True
    skill_file = SKILLS / skill / "SKILL.md"
    if not skill_file.is_file():
        return False
    for line in skill_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            heading = line[2:].strip()
            return bool(heading) and heading.lower() in report.lower()
    return False


def user_invoked(skill: str) -> bool:
    """Whether the skill is hidden from the model and started by the user."""
    skill_file = SKILLS / skill / "SKILL.md"
    if not skill_file.is_file():
        return False
    lines = skill_file.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        if line.strip() == "disable-model-invocation: true":
            return True
    return False
