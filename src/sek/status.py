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
SUMMARY_INTS = ("workspaces", "attention", "features", "tickets", "published_issues")
STATUS_NAMES = ("done", "invalid-done", "in-progress", "invalid")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _empty_summary() -> dict:
    return {
        "workspaces": 0,
        "by_status": {name: 0 for name in STATUS_NAMES},
        "attention": 0,
        "features": 0,
        "tickets": 0,
        "published_issues": 0,
    }


def _validate_summary(summary: object) -> None:
    if not isinstance(summary, dict):
        raise SekError(3, "invalid workspace status output: expected a summary object")
    for key in SUMMARY_INTS:
        if not _is_int(summary.get(key)):
            raise SekError(
                3, f"invalid workspace status output: summary.{key} must be an integer"
            )
    by_status = summary.get("by_status")
    if not isinstance(by_status, dict) or any(
        not isinstance(key, str) or not _is_int(value)
        for key, value in by_status.items()
    ):
        raise SekError(
            3,
            "invalid workspace status output: summary.by_status must map status names to integers",
        )


def _sanitize(value: object) -> str:
    text = "" if value is None else str(value)
    return "".join(
        " "
        if ord(char) < 32 or ord(char) == 127 or 0x80 <= ord(char) <= 0x9F
        else char
        for char in text
    )


def _validate_implementation(item: dict) -> None:
    implementation = item.get("implementation")
    if implementation is None:
        return
    if not isinstance(implementation, dict):
        raise SekError(
            3, "invalid workspace status output: implementation must be an object"
        )
    if not isinstance(implementation.get("status"), str):
        raise SekError(
            3, "invalid workspace status output: implementation.status must be a string"
        )
    if not _is_int(implementation.get("verified")) or not _is_int(
        implementation.get("total")
    ):
        raise SekError(
            3,
            "invalid workspace status output: implementation counts must be integers",
        )
    problems = implementation.get("problems", [])
    if not isinstance(problems, list) or any(
        not isinstance(problem, str) for problem in problems
    ):
        raise SekError(
            3,
            "invalid workspace status output: implementation.problems must be a list of strings",
        )


def _validate_hierarchy(item: dict) -> None:
    _validate_implementation(item)
    features = item.get("features")
    entries = item.get("tickets")
    if not isinstance(features, list) or not isinstance(entries, list):
        raise SekError(
            3,
            "invalid workspace status output: every workspace needs features and tickets lists",
        )
    for feature in features:
        if (
            not isinstance(feature, dict)
            or not isinstance(feature.get("id"), str)
            or not isinstance(feature.get("title"), str)
            or not isinstance(feature.get("spec_ready"), bool)
            or not isinstance(feature.get("tickets"), list)
            or any(not isinstance(ticket, str) for ticket in feature["tickets"])
        ):
            raise SekError(
                3, "invalid workspace status output: malformed feature entry"
            )
    for ticket in entries:
        acceptance = ticket.get("acceptance") if isinstance(ticket, dict) else None
        if (
            not isinstance(ticket, dict)
            or not isinstance(ticket.get("id"), str)
            or not isinstance(ticket.get("title"), str)
            or not isinstance(ticket.get("feature"), str)
            or not isinstance(ticket.get("status"), str)
            or not isinstance(ticket.get("blocked_by"), list)
            or any(not isinstance(item, str) for item in ticket["blocked_by"])
            or not isinstance(acceptance, dict)
            or not _is_int(acceptance.get("checked"))
            or not _is_int(acceptance.get("total"))
            or (ticket.get("issue") is not None and not _is_int(ticket.get("issue")))
            or (
                ticket.get("implementation") is not None
                and not isinstance(ticket.get("implementation"), str)
            )
        ):
            raise SekError(
                3, "invalid workspace status output: malformed ticket entry"
            )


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
    _validate_summary(data.get("summary"))
    for item in data["workspaces"]:
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str) or not item["slug"]:
            raise SekError(
                3, "invalid workspace status output: every workspace needs a slug"
            )
        _validate_hierarchy(item)
    return data


def collect(project: Path) -> dict:
    project = project.resolve()
    planning = project / PLANNING
    if not planning.is_dir():
        return {
            "schema": SCHEMA,
            "project": str(project),
            "summary": _empty_summary(),
            "workspaces": [],
        }
    script = find_script()
    data = _run(script, planning)
    workspaces: list[dict] = []
    for item in data["workspaces"]:
        entry = dict(item)
        entry["path"] = (Path(".sek") / "planning" / item["slug"]).as_posix()
        workspaces.append(entry)
    return {
        "schema": SCHEMA,
        "project": str(project),
        "summary": data["summary"],
        "workspaces": workspaces,
    }


def render_text(data: dict) -> str:
    workspaces = data["workspaces"]
    if not workspaces:
        return f"No planning workspaces in {Path(data['project']) / PLANNING}."
    summary = data.get("summary") or _empty_summary()
    by_status = summary.get("by_status") or {}
    status_text = ", ".join(f"{name}={count}" for name, count in by_status.items())
    lines: list[str] = [
        f"Summary: workspaces={summary.get('workspaces', 0)} ({status_text})"
        f" attention={summary.get('attention', 0)}"
        f" features={summary.get('features', 0)}"
        f" tickets={summary.get('tickets', 0)}"
        f" published_issues={summary.get('published_issues', 0)}"
    ]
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
        implementation = item.get("implementation")
        if isinstance(implementation, dict):
            status = _sanitize(implementation.get("status") or "unknown")
            verified = implementation.get("verified", 0)
            total = implementation.get("total", 0)
            problems = implementation.get("problems") or []
            line = f"  implementation: {status} verified={verified}/{total}"
            if problems:
                line += " problems: " + "; ".join(_sanitize(problem) for problem in problems)
            lines.append(line)
        published = item.get("published") or {}
        issues = published.get("issues") or []
        if issues:
            refs = ", ".join(f"{entry['id']} #{entry['number']}" for entry in issues)
            lines.append(f"  published: {published.get('repo', '')} {refs}".rstrip())
        for problem in published.get("problems", []):
            lines.append(f"  publish problem: {problem}")
        for feature in item.get("features") or []:
            ready = "ready" if feature.get("spec_ready") else "not ready"
            ids = ", ".join(feature.get("tickets") or []) or "none"
            lines.append(
                f"  feature {feature.get('id', '')} {feature.get('title', '')}"
                f" [spec {ready}] tickets: {ids}"
            )
        for ticket in item.get("tickets") or []:
            progress = ticket.get("acceptance") or {}
            progress_text = f"{progress.get('checked', 0)}/{progress.get('total', 0)}"
            extras: list[str] = []
            if ticket.get("feature"):
                extras.append(f"feature={ticket['feature']}")
            if ticket.get("blocked_by"):
                extras.append("blocked_by=" + ",".join(ticket["blocked_by"]))
            if ticket.get("issue") is not None:
                extras.append(f"issue=#{ticket['issue']}")
            extra_text = " " + " ".join(extras) if extras else ""
            lines.append(
                f"    ticket {ticket.get('id', '')} {ticket.get('title', '')}"
                f" [{ticket.get('status', '')}] acceptance={progress_text}{extra_text}"
            )
    return "\n".join(lines)
