"""Read planning workspace status for a project.

The stage and gate judgments live in the plan-it skill's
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
SKILL_NAME = "plan-it"
SCRIPT_NAME = "workspace_status.py"
ENV_SCRIPTS = "SEK_PLAN_IT_SCRIPTS"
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


EXECUTION_LIST_KEYS = ("developing", "verifying", "retrying", "failed", "blocked")
EXECUTION_TICKET_OPTIONAL_STRINGS = (
    "commit",
    "note",
    "started_at",
    "verification_started_at",
    "finished_at",
    "updated_at",
)
TICKET_TIMING_KEYS = (
    "implementation_started_at",
    "implementation_verification_started_at",
    "implementation_finished_at",
    "implementation_updated_at",
)


def _validate_event(event: object) -> None:
    if (
        not isinstance(event, dict)
        or not isinstance(event.get("type"), str)
        or not isinstance(event.get("timestamp"), str)
    ):
        raise SekError(
            3, "invalid workspace status output: malformed execution event"
        )
    for key in ("ticket", "commit", "note", "feature"):
        if event.get(key) is not None and not isinstance(event.get(key), str):
            raise SekError(
                3, f"invalid workspace status output: execution event {key} must be a string"
            )
    attempt = event.get("attempt")
    if attempt is not None and not _is_int(attempt):
        raise SekError(
            3, "invalid workspace status output: execution event attempt must be an integer"
        )


def _validate_execution_ticket(entry: object) -> None:
    if (
        not isinstance(entry, dict)
        or not isinstance(entry.get("id"), str)
        or not isinstance(entry.get("title"), str)
        or not isinstance(entry.get("phase"), str)
        or not _is_int(entry.get("attempts"))
    ):
        raise SekError(
            3, "invalid workspace status output: malformed execution ticket entry"
        )
    for key in EXECUTION_TICKET_OPTIONAL_STRINGS:
        value = entry.get(key)
        if value is not None and not isinstance(value, str):
            raise SekError(
                3,
                f"invalid workspace status output: execution ticket {key} must be a string",
            )


def _validate_execution(item: dict) -> None:
    execution = item.get("execution")
    if execution is None:
        return
    if not isinstance(execution, dict):
        raise SekError(
            3, "invalid workspace status output: execution must be an object"
        )
    started_at = execution.get("started_at")
    if started_at is not None and not isinstance(started_at, str):
        raise SekError(
            3, "invalid workspace status output: execution.started_at must be a string or null"
        )
    next_id = execution.get("next")
    if next_id is not None and not isinstance(next_id, str):
        raise SekError(
            3, "invalid workspace status output: execution.next must be a string or null"
        )
    if not isinstance(execution.get("awaiting_confirmation"), bool):
        raise SekError(
            3,
            "invalid workspace status output: execution.awaiting_confirmation must be a boolean",
        )
    for key in EXECUTION_LIST_KEYS:
        entries = execution.get(key)
        if not isinstance(entries, list):
            raise SekError(
                3, f"invalid workspace status output: execution.{key} must be a list"
            )
        for entry in entries:
            _validate_execution_ticket(entry)
    ready = execution.get("ready")
    if not isinstance(ready, list) or any(
        not isinstance(ticket, str) for ticket in ready
    ):
        raise SekError(
            3, "invalid workspace status output: execution.ready must be a list of ticket ids"
        )
    for key in ("recent_events", "events", "undated_events"):
        if key == "undated_events" and key not in execution:
            continue
        events = execution.get(key)
        if not isinstance(events, list):
            raise SekError(
                3, f"invalid workspace status output: execution.{key} must be a list"
            )
        for event in events:
            _validate_event(event)


def _validate_attempts(attempts: object) -> None:
    if not isinstance(attempts, list) or any(
        not isinstance(entry, dict)
        or entry.get("status") not in ("passed", "failed", "not-entered")
        or any(not isinstance(value, str) for value in entry.values())
        for entry in attempts
    ):
        raise SekError(3, "invalid workspace status output: malformed verification attempts")


def _validate_implementation(item: dict) -> None:
    implementation = item.get("implementation")
    if implementation is None:
        _validate_execution(item)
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
    if "integration" in implementation or "confirmation" in implementation:
        if implementation.get("integration") not in ("pending", "failed", "passed", "unknown"):
            raise SekError(3, "invalid workspace status output: implementation.integration")
        if implementation.get("confirmation") not in ("unconfirmed", "awaiting", "confirmed", "unknown", "not-entered"):
            raise SekError(3, "invalid workspace status output: implementation.confirmation")
    if implementation.get("report") not in (None, "generated", "unavailable", "conflict"):
        raise SekError(3, "invalid workspace status output: implementation.report")
    for key in ("integration_actor", "integration_checks", "integration_next", "integration_reason"):
        if key in implementation and not isinstance(implementation[key], str):
            raise SekError(3, f"invalid workspace status output: implementation.{key}")
    reviewers = implementation.get("reviewers", [])
    if not isinstance(reviewers, list):
        raise SekError(3, "invalid workspace status output: expected reviewer list")
    for reviewer in reviewers:
        if (not isinstance(reviewer, dict)
                or not isinstance(reviewer.get("name"), str)
                or not isinstance(reviewer.get("duty"), str)
                or "ticket" not in reviewer
                or (reviewer["ticket"] is not None and not isinstance(reviewer["ticket"], str))):
            raise SekError(3, "invalid workspace status output: malformed reviewer")
        _validate_attempts(reviewer.get("attempts"))
    problems = implementation.get("problems", [])
    if not isinstance(problems, list) or any(
        not isinstance(problem, str) for problem in problems
    ):
        raise SekError(
            3,
            "invalid workspace status output: implementation.problems must be a list of strings",
        )
    _validate_execution(item)


def _validate_hierarchy(item: dict) -> None:
    _validate_implementation(item)
    owners = item.get("document_owners", {})
    if not isinstance(owners, dict) or not all(isinstance(value, str) for value in owners.values()):
        raise SekError(3, "invalid workspace status output: malformed document owners")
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
            or ("goal" in feature and not isinstance(feature["goal"], str))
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
            or not isinstance(ticket.get("verification_conflict", False), bool)
            or not isinstance(ticket.get("acceptance_criteria", []), list)
            or any(not isinstance(line, str) for line in ticket.get("acceptance_criteria", []))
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
            or (
                ticket.get("scope") is not None
                and not isinstance(ticket.get("scope"), str)
            )
            or any(
                ticket.get(key) is not None and not isinstance(ticket.get(key), str)
                for key in TICKET_TIMING_KEYS
            )
            or any(
                ticket.get(key) is not None and not isinstance(ticket.get(key), str)
                for key in ("implemented_by", "verified_by", "implementation_check")
            )
        ):
            raise SekError(
                3, "invalid workspace status output: malformed ticket entry"
            )
        _validate_attempts(ticket.get("verification_attempts", []))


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
            [sys.executable, "-B", str(script), str(planning), "--json"],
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
    context = {}
    for key in ("project_goal", "project_version"):
        value = data.get(key)
        if isinstance(value, str) and value.isprintable() and value.strip():
            context[key] = value.strip()
    return {
        **context,
        "schema": SCHEMA,
        "project": str(project),
        "summary": data["summary"],
        "workspaces": workspaces,
    }


def uses_implementation(workspace: dict) -> bool:
    return isinstance(workspace, dict) and isinstance(
        workspace.get("implementation"), dict
    )


def ticket_phase(ticket: dict, workspace: dict | None = None) -> str:
    if workspace is not None and uses_implementation(workspace):
        phase = ticket.get("implementation") if isinstance(ticket, dict) else None
        return phase if isinstance(phase, str) and phase else "unknown"
    if isinstance(ticket, dict):
        return str(ticket.get("status") or "pending")
    return "pending"


def _execution_line(execution: dict) -> str:
    def ids(key: str) -> str:
        values = [
            _sanitize(entry.get("id"))
            for entry in execution.get(key) or []
            if isinstance(entry, dict) and entry.get("id")
        ]
        return ",".join(values) or "none"

    started = _sanitize(execution.get("started_at") or "unknown")
    next_id = _sanitize(execution.get("next") or "none")
    return (
        f"  execution: started={started} developing={ids('developing')}"
        f" verifying={ids('verifying')} next={next_id}"
        f" failed={ids('failed')} blocked={ids('blocked')}"
    )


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
            if "integration" in implementation:
                line += (
                    f" integration={implementation['integration']}"
                    f" confirmation={implementation['confirmation']}"
                )
                if implementation.get("report"):
                    line += f" report={implementation['report']}"
            if problems:
                line += " problems: " + "; ".join(_sanitize(problem) for problem in problems)
            lines.append(line)
        execution = item.get("execution")
        if isinstance(execution, dict):
            lines.append(_execution_line(execution))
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
            phase = _sanitize(ticket_phase(ticket, item))
            plan_label = "plan " if uses_implementation(item) else ""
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
                f" [{phase}] {plan_label}acceptance={progress_text}{extra_text}"
            )
    return "\n".join(lines)
