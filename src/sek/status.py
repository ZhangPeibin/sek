"""Read planning workspace status for a project.

The stage and gate judgments live in the task-definition skill's
``scripts/workspace_status.py``. This module locates that script, runs it, and
validates its JSON so there is only one implementation of the checks.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .errors import SekError

SCHEMA = 1
PLANNING = Path(".sek") / "planning"
SKILL_NAME = "task-definition"
SCRIPT_NAME = "workspace_status.py"
ENV_SCRIPTS = "SEK_TASK_DEFINITION_SCRIPTS"
TIMEOUT_SECONDS = 30


def _candidate_dirs(home: Path) -> list[Path]:
    override = os.environ.get(ENV_SCRIPTS)
    if override:
        return [Path(override)]
    candidates = [
        home / ".agents" / "skills" / SKILL_NAME / "scripts",
        home / ".sek" / "cache" / "skills" / SKILL_NAME / "scripts",
    ]
    source = Path(__file__).resolve().parents[2] / "skills" / SKILL_NAME / "scripts"
    candidates.append(source)
    return candidates


def find_script(home: Path | None = None) -> Path:
    home = home or Path.home()
    for directory in _candidate_dirs(home):
        script = directory / SCRIPT_NAME
        if script.is_file():
            return script
    raise SekError(
        1,
        f"{SKILL_NAME} status script is not installed. Run `sek skills install`.",
    )


def _run(script: Path, planning: Path) -> dict:
    try:
        proc = subprocess.run(
            [sys.executable, str(script), str(planning), "--json"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise SekError(1, f"workspace status timed out after {TIMEOUT_SECONDS}s") from exc
    except OSError as exc:
        raise SekError(1, f"cannot run workspace status script {script}: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        message = detail[-1] if detail else f"exit {proc.returncode}"
        raise SekError(1, f"workspace status failed: {message}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise SekError(3, f"invalid workspace status output: {exc}") from exc
    if (
        not isinstance(data, dict)
        or data.get("schema") != SCHEMA
        or not isinstance(data.get("workspaces"), list)
    ):
        raise SekError(
            3,
            "invalid workspace status output: expected schema 1 with a workspaces list",
        )
    for item in data["workspaces"]:
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str) or not item["slug"]:
            raise SekError(
                3, "invalid workspace status output: every workspace needs a slug"
            )
    return data


def collect(project: Path) -> dict:
    project = project.resolve()
    planning = project / PLANNING
    if not planning.is_dir():
        return {"schema": SCHEMA, "project": str(project), "workspaces": []}
    script = find_script()
    data = _run(script, planning)
    workspaces: list[dict] = []
    for item in data["workspaces"]:
        entry = dict(item)
        entry["path"] = (Path(".sek") / "planning" / item["slug"]).as_posix()
        workspaces.append(entry)
    return {"schema": SCHEMA, "project": str(project), "workspaces": workspaces}


def render_text(data: dict) -> str:
    workspaces = data["workspaces"]
    if not workspaces:
        return f"No planning workspaces in {Path(data['project']) / PLANNING}."
    lines: list[str] = []
    for item in workspaces:
        req = f" {item['requirement']}" if item.get("requirement") else ""
        title = f"  {item['title']}" if item.get("title") else ""
        lines.append(f"{item['slug']}: {item['status']}{req}{title}")
        lines.append(f"  stage: {item['current_stage']}")
        attention = item.get("attention")
        if attention:
            where = f" at {attention['stage']}" if attention.get("stage") else ""
            lines.append(
                f"  attention: {attention['kind']}{where}: {attention['message']}"
            )
        stages = " ".join(
            f"{stage['id']}={stage['status']}" for stage in item.get("stages", [])
        )
        if stages:
            lines.append(f"  stages: {stages}")
        published = item.get("published") or {}
        issues = published.get("issues") or []
        if issues:
            refs = ", ".join(f"{entry['id']} #{entry['number']}" for entry in issues)
            lines.append(f"  published: {published.get('repo', '')} {refs}".rstrip())
        for problem in published.get("problems", []):
            lines.append(f"  publish problem: {problem}")
    return "\n".join(lines)
