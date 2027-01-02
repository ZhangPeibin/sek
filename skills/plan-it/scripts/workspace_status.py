#!/usr/bin/env python3
"""Print the status of every plan-it workspace under a planning directory.

    python3 scripts/workspace_status.py <planning-dir> [--json]

The output is a read-only schema 1 view: no file is written and no command is
run. With --json it prints one document with the workspaces sorted by slug.
Stages are reported with the state recorded in ``metadata/workflow.yaml`` and
the state computed from the current artifacts, verification records, and
approval entries:

- ``pending``: recorded pending and no artifact or verification record exists.
- ``in-progress``: recorded pending, work has started, and no stale or failed
  verification was found.
- ``awaiting-approval``: an approval gate is recorded pending and every check,
  verification record, and verdict passes.
- ``verified``: a verify-only stage passes its checks and verification.
- ``approved``: an approval gate is recorded approved and its approval entry
  still matches the artifacts.
- ``needs-attention``: verification failed, evidence went stale, or a recorded
  verified/approved stage no longer passes.

Exit codes: 0 output produced, 2 the planning directory is unusable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from check_state import check as check_state_workspace, parse_state
from delivery_evidence import read_delivery
from planning_common import (
    AC,
    AC_CHECKBOX,
    AC_DEFINITION,
    FEATURE,
    SENSITIVE_EVIDENCE,
    STAGES,
    TICKET,
    artifact_rel,
    check_all,
    check_brief,
    check_plan,
    check_report,
    check_specs,
    check_tickets,
    check_verifications,
    digest,
    duplicate_acceptance_sections,
    feature_rows,
    has_heading,
    parse_verification,
    read,
    section,
    spec_feature,
    specs,
    ticket_blocked_by,
    ticket_covers,
    ticket_id,
    ticket_parent,
    ticket_spec,
    tickets,
)

SCHEMA = 1
WORKFLOW = "plan-it@3"
IMPLEMENTATION_STATUSES = ("pending", "in-progress", "completed", "failed", "blocked")
IMPLEMENTATION_PHASES = ("pending", "in-progress", "verifying", "verified", "failed", "blocked")
GATES = {
    "requirement": "Requirement",
    "tickets": "Plan",
    "final-check": "Report",
}
STAGE_CHECKS = {
    "requirement": check_brief,
    "code-plan": check_plan,
    "specs": check_specs,
    "tickets": check_tickets,
    "final-check": check_all,
}
ARTIFACT_GLOBS = {
    "requirement": ("requirement-brief.md",),
    "code-plan": ("code-plan.md",),
    "specs": ("specs/*.md",),
    "tickets": ("tickets/*.md",),
    "final-check": ("reports/consistency-report.md",),
}
VERIFICATION_GLOBS = {
    "requirement": ("metadata/verification/requirement.md",),
    "code-plan": ("metadata/verification/code-plan.md",),
    "specs": ("metadata/verification/specs/*.md",),
    "tickets": ("metadata/verification/tickets/*.md",),
    "final-check": (),
}
REPORT_PATH = "reports/consistency-report.md"
EXECUTION_TIMING_FIELDS = (
    "started_at",
    "verification_started_at",
    "finished_at",
    "updated_at",
)


def _matches(workspace: Path, patterns: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    for pattern in patterns:
        path = workspace / pattern
        if "*" in pattern:
            found.extend(item for item in sorted(workspace.glob(pattern)) if item.is_file())
        elif path.is_file():
            found.append(path)
    return found


def _relative(workspace: Path, paths: list[Path]) -> list[str]:
    return [path.relative_to(workspace).as_posix() for path in paths]


def _updated_at(workspace: Path) -> str:
    stamps = [path.stat().st_mtime for path in workspace.rglob("*") if path.is_file()]
    if not stamps:
        return ""
    return (
        datetime.fromtimestamp(max(stamps), timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _requirement(brief: str) -> str:
    match = re.search(r"\bREQ-\d+\b", brief)
    return match.group(0) if match else ""


def _title(brief: str) -> str:
    for line in brief.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def _verification(workspace: Path, stage: str) -> dict:
    if stage == "final-check":
        return {"records": [], "problems": check_report(workspace)}
    records = []
    for path in _matches(workspace, VERIFICATION_GLOBS[stage]):
        parsed = parse_verification(path)
        records.append(
            {
                "path": path.relative_to(workspace).as_posix(),
                "verdict": _safe_text(parsed["verdict"]),
                "verifier": _safe_text(parsed["verifier"]),
                "feature": _safe_text(parsed["feature"]),
                "stage": _safe_text(parsed["stage"]),
                "checked": _safe_text(parsed["checked"]),
                "findings": _safe_text(parsed["findings"]),
            }
        )
    return {
        "records": records,
        "problems": check_verifications(workspace, stage=stage),
    }


def _approval(workspace: Path, state: dict, stage: str, raw_stage: dict) -> tuple[dict | None, list[str]]:
    ids: list[str] = []
    single = str(raw_stage.get("approval_id", "") or "")
    if single:
        ids.append(single)
    ids.extend(str(item) for item in raw_stage.get("approval_ids", []) or [] if item)
    if not ids:
        return None, []

    entries = {
        entry.get("id"): entry
        for entry in state.get("approvals", [])
        if isinstance(entry, dict) and entry.get("id")
    }
    problems: list[str] = []
    approved_at = ""
    for approval_id in ids:
        entry = entries.get(approval_id)
        if entry is None:
            problems.append(f"approval {approval_id} is missing")
            continue
        if entry.get("status") != "approved":
            problems.append(
                f"approval {approval_id} is {entry.get('status') or 'unknown'}"
            )
        if entry.get("stage") != stage:
            problems.append(
                f"approval {approval_id} names stage "
                f"{entry.get('stage') or 'none'}, expected {stage}"
            )
        if entry.get("approved_at"):
            approved_at = str(entry["approved_at"])
        for item in entry.get("artifacts", []) or []:
            if not isinstance(item, dict):
                continue
            name = item.get("artifact", "") or ""
            want = str(item.get("sha256", "") or "")
            if not name:
                continue
            path = workspace / name
            if not path.is_file():
                problems.append(f"approval {approval_id}: missing {name}")
            elif want and digest(path) != want.lower():
                problems.append(f"approval {approval_id}: hash mismatch for {name}")

    return {"ids": ids, "approved_at": approved_at, "problems": problems}, problems


def _stage_status(workspace: Path, state: dict, stage: str) -> dict:
    raw_stage = (state.get("stages", {}) or {}).get(stage) or {}
    recorded = str(raw_stage.get("status", "") or "pending")
    checks = STAGE_CHECKS[stage](workspace)
    verification = _verification(workspace, stage)
    approval, approval_problems = _approval(workspace, state, stage, raw_stage)
    artifacts = _relative(workspace, _matches(workspace, ARTIFACT_GLOBS[stage]))

    verification_failed = any(
        record["verdict"] != "pass" for record in verification["records"]
    )
    if (
        stage == "final-check"
        and (workspace / REPORT_PATH).is_file()
        and verification["problems"]
    ):
        verification_failed = True
    stale = any(
        "hash mismatch" in problem
        for problem in verification["problems"] + approval_problems
    )
    problems = checks + verification["problems"] + approval_problems
    gate = "approval" if stage in GATES else "verify"
    started = bool(artifacts) or bool(verification["records"])

    if recorded == "approved":
        computed = "approved" if not problems and not verification_failed else "needs-attention"
    elif recorded == "verified":
        computed = "verified" if not problems and not verification_failed else "needs-attention"
    elif recorded == "pending":
        if verification_failed:
            computed = "needs-attention"
        elif not problems:
            computed = "awaiting-approval" if gate == "approval" else "verified"
        elif stale:
            computed = "needs-attention"
        else:
            computed = "in-progress" if started else "pending"
    else:
        computed = "needs-attention"

    result = {
        "id": stage,
        "gate": gate,
        "approval_name": GATES.get(stage, ""),
        "recorded": recorded,
        "status": computed,
        "approval": approval,
        "artifacts": artifacts,
        "checks": checks,
        "verification": verification,
        "verification_failed": verification_failed,
        "stale": stale,
        "written_by": _safe_text(raw_stage.get("written_by")),
        "checked_by": _safe_text(raw_stage.get("checked_by")),
    }
    if raw_stage.get("written_check"):
        result["written_check"] = _safe_text(raw_stage["written_check"])
    if stage == "requirement":
        result["source"] = (workspace / "metadata" / "requirement-source.md").is_file()
    return result


def _published(workspace: Path) -> dict | None:
    path = workspace / "metadata" / "github.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "repo": "",
            "issues": [],
            "problems": [f"metadata/github.json: {exc}"],
        }
    if not isinstance(data, dict) or not isinstance(data.get("issues", {}), dict):
        return {
            "repo": "",
            "issues": [],
            "problems": ["metadata/github.json: expected an object with issues"],
        }
    issues = []
    for key, item in sorted(data.get("issues", {}).items()):
        if ":" not in key or not isinstance(item, dict):
            continue
        number = item.get("number")
        if not isinstance(number, int):
            continue
        kind, artifact_id = key.split(":", 1)
        if kind not in ("spec", "ticket") or not artifact_id:
            continue
        issues.append({"kind": kind, "id": artifact_id, "number": number})
    return {
        "repo": str(data.get("repo", "") or ""),
        "issues": issues,
        "problems": [],
    }


CHECKBOX = re.compile(r"^\s*[-*]\s+\[([ xX])\](?:\s|$)")
SPEC_HEADING = re.compile(r"^#\s+(?:Feature Spec\s+)?(F\d{3})\s*[:—–-]\s*(.+?)\s*$")


def _spec_title(text: str, feature_id: str) -> str:
    for line in text.splitlines():
        match = SPEC_HEADING.match(line.strip())
        if match and match.group(1) == feature_id:
            return match.group(2)
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return feature_id


def _ticket_title(text: str, ticket: str) -> str:
    for line in text.splitlines():
        if not line.startswith("# "):
            continue
        heading = line[2:].strip()
        match = re.match(rf"^{re.escape(ticket)}\s*[:—–-]?\s*(.*?)\s*$", heading)
        if match:
            return match.group(1)
        return heading
    return ""


def _ticket_scope(text: str) -> str:
    body = section(text, "Scope")
    parts: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("- ", "* ")):
            stripped = stripped[2:].strip()
        if stripped:
            parts.append(stripped)
    return " ".join(parts)


def _checkbox_progress(text: str) -> dict:
    body = section(text, "Acceptance Criteria")
    checked = 0
    total = 0
    for line in body.splitlines():
        match = CHECKBOX.match(line)
        if not match:
            continue
        total += 1
        if match.group(1) in ("x", "X"):
            checked += 1
    return {"checked": checked, "total": total}


def _ticket_status(progress: dict) -> str:
    checked = int(progress.get("checked", 0))
    total = int(progress.get("total", 0))
    if total > 0 and checked == total:
        return "done"
    if 0 < checked < total:
        return "in-progress"
    return "pending"


def _criteria_by_id(text: str, feature: str) -> dict[str, str]:
    """Index unambiguous definitions once per Spec, preserving the original wording."""
    header = text.partition("\n## ")[0]
    heading = SPEC_HEADING.match(header.partition("\n")[0])
    if (
        re.findall(r"^\*\*Feature:\*\*[ \t]*(\S+)", header, re.M) != [feature]
        or (heading and heading[1] != feature)
        or duplicate_acceptance_sections(text)
    ):
        return {}
    definitions: dict[str, str] = {}
    for line in section(text, "Acceptance Criteria").splitlines():
        match = AC_DEFINITION.match(line.strip())
        if not match:
            continue
        ac = match[2]
        if ac in definitions:
            return {}
        description = re.split(r"[:：]", line, maxsplit=1)[1].strip()
        definitions[ac] = f"{ac} {_safe_text(description)}"
    return definitions


def _acceptance_scope(text: str, ticket: str, declared: str, definitions: dict[str, str]) -> list[str]:
    """Resolve planned scope only. Checkbox state never implies verification."""
    header = text.partition("\n## ")[0]
    targets = re.findall(r"^\*\*Spec:\*\*[ \t]*(.*)$", header, re.M)
    if (
        [artifact_rel(value) for value in targets] != [declared]
        or header.count("**Parent Feature:**") != 1
        or TICKET.findall(header.partition("\n")[0])[:1] != [ticket]
        or duplicate_acceptance_sections(text)
    ):
        return []
    if has_heading(text, "Requirements"):
        # Older tickets declare the mapping separately from their prose checkboxes.
        ids = ticket_covers(text)
    else:
        ids = set()
        for line in section(text, "Acceptance Criteria").splitlines():
            if not line.strip():
                continue
            match = AC_CHECKBOX.match(line.strip())
            if not match or match[1] in ids or AC.findall(line) != [match[1]]:
                return []
            ids.add(match[1])
    if not ids.issubset(definitions):
        return []
    return [description for ac, description in definitions.items() if ac in ids]


def _spec_ready(workspace: Path, feature_id: str, spec_path: Path) -> bool:
    record = workspace / "metadata" / "verification" / "specs" / f"{feature_id}.md"
    if not record.is_file():
        return False
    parsed = parse_verification(record)
    if parsed["stage"] != "specs" or parsed["feature"] != feature_id:
        return False
    if "fresh" not in parsed["verifier"].lower():
        return False
    if parsed["verdict"] != "pass":
        return False
    if not parsed["checked"] or not parsed["findings"]:
        return False
    expected = {
        "code-plan.md": workspace / "code-plan.md",
        spec_path.relative_to(workspace).as_posix(): spec_path,
    }
    if set(parsed["inputs"]) != set(expected):
        return False
    for name, path in expected.items():
        if not path.is_file() or digest(path) != parsed["inputs"][name].lower():
            return False
    return True


def _hierarchy(
    workspace: Path, published: dict | None,
) -> tuple[list[dict], list[dict], dict[str, str]]:
    rows = feature_rows(read(workspace / "code-plan.md"))
    owners: dict[str, str] = {}
    spec_paths: dict[str, Path] = {}
    spec_titles: dict[str, str] = {}
    spec_goals: dict[str, str] = {}
    criteria: dict[str, dict[str, str]] = {}
    for path in specs(workspace):
        text = read(path)
        match = FEATURE.search(path.name)
        filename_id = match.group(0) if match else ""
        feature_id = spec_feature(text) or filename_id
        if filename_id and filename_id != feature_id:
            feature_id = ""
        owners[path.relative_to(workspace).as_posix()] = feature_id
        if not feature_id or feature_id in spec_paths:
            criteria.pop(feature_id, None)
            continue
        if filename_id == feature_id and not (path.is_symlink() or path.parent.is_symlink()):
            criteria[feature_id] = _criteria_by_id(text, feature_id)
        spec_paths[feature_id] = path
        spec_titles[feature_id] = _spec_title(text, feature_id)
        goal = section(text, "Goal").strip()
        if goal:
            spec_goals[feature_id] = _safe_text(goal)

    features: list[dict] = []
    by_feature: dict[str, dict] = {}
    for feature_id in sorted(set(rows) | set(spec_paths)):
        title = rows[feature_id][0] if feature_id in rows and rows[feature_id] else ""
        if not title:
            title = spec_titles.get(feature_id) or feature_id
        spec_path = spec_paths.get(feature_id)
        feature = {
            "id": feature_id,
            "title": title,
            "spec_ready": bool(spec_path and _spec_ready(workspace, feature_id, spec_path)),
            "tickets": [],
        }
        if feature_id in spec_goals:
            feature["goal"] = spec_goals[feature_id]
        features.append(feature)
        by_feature[feature_id] = feature

    published_map: dict[tuple[str, str], int] = {}
    if isinstance(published, dict):
        for issue in published.get("issues", []) or []:
            if isinstance(issue, dict) and isinstance(issue.get("number"), int):
                published_map[
                    (str(issue.get("kind", "")), str(issue.get("id", "")))
                ] = issue["number"]

    ticket_entries: list[dict] = []
    ticket_paths = tickets(workspace)
    id_counts = Counter(ticket_id(path) for path in ticket_paths)
    for path in ticket_paths:
        ticket = ticket_id(path)
        if not ticket:
            continue
        text = read(path)
        parent = ticket_parent(text) or ""
        declared = ticket_spec(text)
        if declared:
            # Missing files can still contradict the declared parent by name.
            match = FEATURE.match(Path(declared).name)
            if owners.get(declared, parent) != parent or (match and match[0] != parent):
                parent = ""
        owners[path.relative_to(workspace).as_posix()] = parent
        progress = _checkbox_progress(text)
        entry = {
            "id": ticket,
            "title": _ticket_title(text, ticket),
            "scope": _ticket_scope(text),
            "feature": parent,
            "status": _ticket_status(progress),
            "blocked_by": sorted(ticket_blocked_by(text)),
            "acceptance": progress,
            "issue": published_map.get(("ticket", ticket)),
        }
        if (
            parent in criteria and declared and spec_paths[parent] == workspace / declared
            and id_counts[ticket] == 1 and not (path.is_symlink() or path.parent.is_symlink())
        ):
            scope = _acceptance_scope(text, ticket, declared, criteria[parent])
            if scope:
                entry["acceptance_criteria"] = scope
        ticket_entries.append(entry)
        if parent in by_feature:
            by_feature[parent]["tickets"].append(ticket)

    ticket_entries.sort(key=lambda item: item["id"])
    for feature in features:
        feature["tickets"].sort()
    return features, ticket_entries, owners


def _safe_text(value: object) -> str:
    text = "" if value is None else str(value)
    if SENSITIVE_EVIDENCE.search(text):
        return "已隐藏"
    return "".join(
        " "
        if ord(char) < 32 or ord(char) == 127 or 0x80 <= ord(char) <= 0x9F
        else char
        for char in text
    )


def _valid_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _clean_timestamp(value: object) -> str | None:
    if not _valid_timestamp(value):
        return None
    return _safe_text(str(value).strip())


def _execution_events(raw_events: object) -> list[dict]:
    if not isinstance(raw_events, list):
        return []
    events: list[dict] = []
    for raw in raw_events:
        if not isinstance(raw, dict):
            continue
        event_type = raw.get("type")
        timestamp = _clean_timestamp(raw.get("timestamp"))
        if not isinstance(event_type, str) or not event_type.strip():
            continue
        event: dict = {"type": _safe_text(event_type.strip()), "timestamp": timestamp or ""}
        if "feature" in raw:
            feature = raw["feature"]
            event["feature"] = _safe_text(feature.strip()) if isinstance(feature, str) else ""
        ticket = raw.get("ticket")
        if isinstance(ticket, str) and ticket.strip():
            event["ticket"] = _safe_text(ticket.strip())
        attempt = raw.get("attempt")
        if isinstance(attempt, int) and not isinstance(attempt, bool) and attempt >= 0:
            event["attempt"] = attempt
        for key in ("commit", "note"):
            value = raw.get(key)
            if isinstance(value, str) and value.strip():
                event[key] = _safe_text(value.strip())
        events.append(event)
    return events


def _execution_entry(ticket: dict, detail: dict) -> dict:
    entry: dict = {
        "id": str(ticket.get("id") or ""),
        "title": str(ticket.get("title") or ""),
        "phase": str(detail.get("status") or "pending"),
        "attempts": int(detail.get("attempts", 0)),
    }
    for key in ("commit", "note"):
        if detail.get(key):
            entry[key] = detail[key]
    for field in EXECUTION_TIMING_FIELDS:
        if detail.get(field):
            entry[field] = detail[field]
    return entry


def _execution(
    data: dict,
    details: dict[str, dict],
    ticket_entries: list[dict],
) -> dict:
    verified_ids = {
        str(ticket.get("id") or "")
        for ticket in ticket_entries
        if details.get(str(ticket.get("id") or ""), {}).get("status") == "verified"
    }
    developing: list[dict] = []
    verifying: list[dict] = []
    retrying: list[dict] = []
    failed: list[dict] = []
    blocked: list[dict] = []
    ready: list[str] = []
    for ticket in sorted(
        ticket_entries, key=lambda item: str(item.get("id") or "")
    ):
        ticket_id = str(ticket.get("id") or "")
        detail = details.get(ticket_id, {"status": "pending"})
        entry = _execution_entry(ticket, detail)
        phase = entry["phase"]
        if phase == "in-progress":
            developing.append(entry)
        elif phase == "verifying":
            verifying.append(entry)
        elif phase == "failed":
            failed.append(entry)
        elif phase == "blocked":
            blocked.append(entry)
        elif phase == "pending":
            if entry["attempts"] > 0:
                retrying.append(entry)
            elif all(
                blocker in verified_ids
                for blocker in ticket.get("blocked_by") or []
            ):
                ready.append(ticket_id)
    records = _execution_events(data.get("events"))
    events = [event for event in records if event["timestamp"]]
    return {
        "started_at": _clean_timestamp(data.get("started_at")),
        "developing": developing,
        "verifying": verifying,
        "retrying": retrying,
        "ready": ready,
        "next": ready[0] if ready else None,
        "failed": failed,
        "blocked": blocked,
        "awaiting_confirmation": data.get("awaiting_confirmation") is True,
        "undated_events": [event for event in records if not event["timestamp"]],
        "recent_events": list(reversed(events)),
        "events": events,
    }


def _reviewers(raw: object, ticket_ids: set[str]) -> list[dict] | None:
    """Read optional specialist evidence independently of ticket and delivery gates."""
    if not isinstance(raw, list):
        return None
    seen = set()
    for role in raw:
        if not isinstance(role, dict) or set(role) != {"name", "ticket", "duty", "attempts"}:
            return None
        ticket = role["ticket"]
        if ticket is not None and (not isinstance(ticket, str) or ticket not in ticket_ids):
            return None
        fields = [role["name"], role["duty"]]
        if not isinstance(role["attempts"], list):
            return None
        for attempt in role["attempts"]:
            if not isinstance(attempt, dict) or attempt.get("status") not in ("passed", "failed", "not-entered"):
                return None
            if set(attempt) - {"status", "actor", "note", "next_step"}:
                return None
            if attempt["status"] == "not-entered" and "actor" in attempt:
                return None
            fields.extend(attempt.values())
        if any(not isinstance(value, str) or not value.strip() or len(value) > 2048
               or not value.isprintable() or SENSITIVE_EVIDENCE.search(value) for value in fields):
            return None
        key = role["name"], ticket
        if key in seen:
            return None
        seen.add(key)
    return raw


def _ticket_reviews(events: object, tickets: list[dict]) -> None:
    """Pair each verdict only with its own ticket's open verification, in event order."""
    if not isinstance(events, list):
        return
    owners = {ticket["id"]: ticket for ticket in tickets}
    implementers = {}
    active = {}
    outcomes = {"verification_retry": "failed", "verification_failure": "failed",
                "verification_pass": "passed"}
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get("ticket"), str):
            continue
        key = event["ticket"]
        ticket = owners.get(key)
        if not ticket or event.get("feature", ticket.get("feature")) != ticket.get("feature"):
            continue
        kind = event.get("type")
        raw_agent = event.get("agent")
        agent = _safe_text(raw_agent.strip()) if isinstance(raw_agent, str) else ""
        if kind in ("ticket_start", "ticket_pending_reset", "ticket_block"):
            active.pop(key, None)
            implementers[key] = agent if kind == "ticket_start" else ""
            continue
        actor = " / ".join(_safe_text(event[field].strip()) for field in ("agent", "model")
                           if isinstance(event.get(field), str) and event[field].strip())
        if kind == "verification_start":
            active[key] = actor, agent
        elif isinstance(kind, str) and kind in outcomes:
            started, started_by = active.pop(key, ("", ""))
            note = event.get("note")
            ticket.setdefault("verification_attempts", []).append({
                "status": outcomes[kind], "actor": actor or started,
                # A display label may contain only a model. Keep identities separate.
                "implementer": implementers.get(key, ""), "verifier": agent or started_by,
                "note": _safe_text(note) if isinstance(note, str) else "",
            })


def _delivery(implementation: dict, raw_events: object) -> tuple[str, str]:
    """Interpret workspace outcomes separately from individual ticket phases."""
    status = implementation["status"]
    total = implementation["total"]
    if not total or implementation["verified"] != total:
        return "pending", "unconfirmed"
    if status == "failed":
        return "failed", "unconfirmed"
    # Untimed events still determine delivery in recorded order.
    events = raw_events if isinstance(raw_events, list) else []
    last_event = events[-1].get("type") if events and isinstance(events[-1], dict) else None
    if status == "completed":
        # Older resume commands also wrote completed without a confirmation.
        if last_event == "report_confirmed" and not implementation["awaiting_confirmation"]:
            return "passed", "confirmed"
        return "unknown", "unknown"
    if status == "in-progress" and implementation["awaiting_confirmation"]:
        return "passed", "awaiting"
    if last_event == "report_rejected":
        # Resuming a pending report preserves the original integration result.
        for index in range(len(events) - 2, -1, -1):
            event = events[index]
            kind = event.get("type") if isinstance(event, dict) else None
            if kind == "awaiting_confirmation":
                return "passed", "unconfirmed"
            if kind != "workspace_resume":
                break
        return "unknown", "unconfirmed"
    return "pending", "unconfirmed"


def _implementation(
    workspace: Path,
    ticket_entries: list[dict],
) -> tuple[dict | None, dict[str, dict], dict | None]:
    path = workspace / "metadata" / "implementation.json"
    if not path.is_file():
        return None, {}, None
    ticket_ids = [str(item.get("id") or "") for item in ticket_entries]
    problems: list[str] = []
    data: object = None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        problems.append(_safe_text(f"implementation state unreadable: {exc}"))
    if not isinstance(data, dict):
        problems.append("implementation state root must be an object")
        data = {}
    status = data.get("status")
    if not isinstance(status, str) or status not in IMPLEMENTATION_STATUSES:
        problems.append(_safe_text(f"invalid implementation status: {status!r}"))
        status = "unknown"
    raw_tickets = data.get("tickets", {})
    if not isinstance(raw_tickets, dict):
        problems.append("implementation tickets must be an object")
        raw_tickets = {}
    if problems:
        return (
            {"status": "unknown", "verified": 0, "total": len(ticket_ids),
             "problems": problems, "awaiting_confirmation": False},
            {key: {"status": "unknown"} for key in ticket_ids},
            None,
        )
    _ticket_reviews(data.get("events"), ticket_entries)
    details: dict[str, dict] = {}
    for ticket in ticket_entries:
        ticket_id = ticket["id"]
        raw_entry = raw_tickets.get(ticket_id)
        if ticket_id not in raw_tickets:
            details[ticket_id] = {"status": "pending"}
            continue
        phase = raw_entry.get("status") if isinstance(raw_entry, dict) else None
        if not isinstance(phase, str) or phase not in IMPLEMENTATION_PHASES:
            problems.append(_safe_text(f"invalid implementation phase for {ticket_id}: {phase!r}"))
            details[ticket_id] = {"status": "unknown"}
            continue
        attempts = ticket.get("verification_attempts")
        expected = {"verified": "passed", "failed": "failed"}.get(phase)
        if attempts and expected and attempts[-1]["status"] != expected:
            # Reconcile before progress, dependency readiness and delivery are computed.
            problems.append(f"{ticket_id} 验证记录冲突")
            ticket["verification_conflict"] = True
            phase = "unknown"
        detail: dict = {"status": phase}
        commit = raw_entry.get("commit")
        if isinstance(commit, str) and commit.strip():
            detail["commit"] = _safe_text(commit.strip())
        attempts = raw_entry.get("attempts")
        if isinstance(attempts, int) and not isinstance(attempts, bool):
            detail["attempts"] = attempts
        note = raw_entry.get("note")
        if isinstance(note, str) and note.strip():
            detail["note"] = _safe_text(note.strip())
        for field in ("implemented_by", "verified_by", "implementation_check"):
            value = raw_entry.get(field)
            if isinstance(value, str) and value.strip():
                detail[field] = _safe_text(value.strip())
        for field in EXECUTION_TIMING_FIELDS:
            timestamp = _clean_timestamp(raw_entry.get(field))
            if timestamp is not None:
                detail[field] = timestamp
        details[ticket_id] = detail
    if problems:
        status = "unknown"
        data["awaiting_confirmation"] = False
    return (
        {
            "status": status,
            "verified": sum(details[key]["status"] == "verified" for key in ticket_ids),
            "total": len(ticket_ids),
            "problems": problems,
            "awaiting_confirmation": data.get("awaiting_confirmation") is True,
        },
        details,
        data,
    )


def _summary(workspaces: list[dict]) -> dict:
    by_status = {"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0}
    attention = 0
    features = 0
    ticket_count = 0
    published_issues = 0
    for item in workspaces:
        status = str(item.get("status", ""))
        by_status[status] = by_status.get(status, 0) + 1
        if item.get("attention"):
            attention += 1
        features += len(item.get("features") or [])
        ticket_count += len(item.get("tickets") or [])
        published = item.get("published")
        if isinstance(published, dict):
            published_issues += len(published.get("issues") or [])
    return {
        "workspaces": len(workspaces),
        "by_status": by_status,
        "attention": attention,
        "features": features,
        "tickets": ticket_count,
        "published_issues": published_issues,
    }


def _stage_message(stage: dict) -> str:
    if stage["verification_failed"]:
        for record in stage["verification"]["records"]:
            if record["verdict"] != "pass":
                return f"{record['path']}: verdict is {record['verdict'] or 'missing'}"
        if stage["verification"]["problems"]:
            return stage["verification"]["problems"][0]
    for problem in (
        stage["checks"]
        + stage["verification"]["problems"]
        + ((stage["approval"] or {}).get("problems") or [])
    ):
        return problem
    return "stage needs attention"


def _attention(
    overall: str,
    stages: list[dict],
    state_checks: list[str],
    problems: list[str],
    current: str,
) -> dict | None:
    if overall in ("invalid", "invalid-done"):
        first = state_checks[0] if state_checks else problems[0]
        return {"kind": "invalid", "stage": None, "message": first}
    for stage in stages:
        if stage["status"] != "needs-attention":
            continue
        if stage["verification_failed"] or stage["stale"]:
            if stage["verification_failed"]:
                kind = "verification"
            else:
                kind = "stale"
        else:
            kind = "stale"
        return {
            "kind": kind,
            "stage": stage["id"],
            "message": _stage_message(stage),
        }
    for stage in stages:
        if stage["id"] == current and stage["status"] == "awaiting-approval":
            return {
                "kind": "approval",
                "stage": stage["id"],
                "approval_name": stage["approval_name"],
                "message": f"{stage['approval_name']} is ready for approval",
            }
    return None


def workspace_status(workspace: Path) -> dict:
    state_path = workspace / "metadata" / "workflow.yaml"
    problems: list[str] = []
    state: dict = {}
    if not state_path.is_file():
        problems.append("missing metadata/workflow.yaml")
    else:
        state, parse_problems = parse_state(read(state_path))
        problems.extend(parse_problems)

    workflow = str(state.get("workflow", "") or "")
    raw_status = str(state.get("status", "") or "in-progress")
    if state_path.is_file():
        if workflow != WORKFLOW:
            problems.append(f"unsupported workflow {workflow!r}; expected {WORKFLOW!r}")
        if raw_status not in ("in-progress", "done"):
            problems.append(
                f"workflow status is {raw_status!r}; expected 'in-progress' or 'done'"
            )
    structured = not problems

    stages = [_stage_status(workspace, state, stage) for stage in STAGES]
    state_checks: list[str] = []
    if structured and raw_status == "done":
        state_checks = check_state_workspace(workspace)
        problems.extend(state_checks)

    if not structured:
        overall = "invalid"
    elif raw_status == "done":
        overall = "done" if not state_checks else "invalid-done"
    else:
        overall = "in-progress"

    current = next(
        (stage["id"] for stage in stages if stage["status"] not in ("approved", "verified")),
        "done",
    )
    brief = read(workspace / "requirement-brief.md")
    published = _published(workspace)
    features, ticket_entries, owners = _hierarchy(workspace, published)
    implementation, details, implementation_data = _implementation(
        workspace, ticket_entries
    )
    execution = None
    if implementation is not None:
        for ticket in ticket_entries:
            detail = details.get(ticket["id"], {})
            ticket["implementation"] = detail.get("status", "pending")
            if detail.get("commit"):
                ticket["implementation_commit"] = detail["commit"]
            if "attempts" in detail:
                ticket["implementation_attempts"] = detail["attempts"]
            if detail.get("note"):
                ticket["implementation_note"] = detail["note"]
            for field in ("implemented_by", "verified_by", "implementation_check"):
                if detail.get(field):
                    ticket[field] = detail[field]
            for field in EXECUTION_TIMING_FIELDS:
                if detail.get(field):
                    ticket[f"implementation_{field}"] = detail[field]
        if implementation_data is not None:
            if "reviewers" in implementation_data:
                reviewers = _reviewers(implementation_data["reviewers"], set(details))
                if reviewers is None:
                    implementation["problems"].append("invalid specialist review evidence")
                else:
                    implementation["reviewers"] = reviewers
            execution = _execution(implementation_data, details, ticket_entries)
            implementation["integration"], implementation["confirmation"] = _delivery(
                implementation, implementation_data.get("events")
            )
            implementation.update(read_delivery(workspace, implementation, implementation_data))
    result = {
        "slug": workspace.name,
        "title": _title(brief),
        "goal": _safe_text(section(brief, "Business Goal").strip()),
        "requirement": _requirement(brief),
        "workflow": workflow,
        "publish": str(state.get("publish", "") or ""),
        "status": overall,
        "current_stage": current,
        "attention": _attention(overall, stages, state_checks, problems, current),
        "problems": problems,
        "stages": stages,
        "features": features,
        "tickets": ticket_entries,
        "document_owners": owners,
        "ownership_conflict": any(not owner for owner in owners.values()),
        "published": published,
        "updated_at": _updated_at(workspace),
    }
    for key, heading in (("project_goal", "Project Goal"), ("project_version", "Project Version")):
        value = section(brief, heading).strip()
        if value:
            result[key] = _safe_text(value)
    if implementation is not None:
        result["implementation"] = implementation
        if implementation.get("integration") == "failed" and not result["attention"]:
            result["attention"] = {
                "kind": "integration",
                "stage": None,
                "message": "Integration failed after all tickets were verified",
            }
    if execution is not None:
        result["execution"] = execution
    return result


def collect(planning_dir: Path) -> dict:
    workspaces = [
        workspace_status(path)
        for path in sorted(planning_dir.iterdir(), key=lambda item: item.name)
        if path.is_dir()
    ]
    data = {"schema": SCHEMA, "summary": _summary(workspaces), "workspaces": workspaces}
    # Only promote explicit project metadata when the briefs agree.
    for key in ("project_goal", "project_version"):
        values = {item.pop(key) for item in workspaces if key in item}
        if len(values) == 1:
            data[key] = values.pop()
    return data


def _execution_line(execution: dict) -> str:
    def ids(key: str) -> str:
        values = [
            str(entry.get("id") or "")
            for entry in execution.get(key) or []
            if isinstance(entry, dict) and entry.get("id")
        ]
        return ",".join(values) or "none"

    started = _safe_text(execution.get("started_at") or "unknown")
    next_id = _safe_text(execution.get("next") or "none")
    return (
        f"  execution: started={started} developing={ids('developing')}"
        f" verifying={ids('verifying')} next={next_id}"
        f" failed={ids('failed')} blocked={ids('blocked')}"
    )


def render_text(data: dict) -> str:
    if not data["workspaces"]:
        return "No planning workspaces."
    lines: list[str] = []
    for item in data["workspaces"]:
        req = f" {item['requirement']}" if item["requirement"] else ""
        title = f"  {item['title']}" if item["title"] else ""
        lines.append(f"{item['slug']}: {item['status']}{req}{title}")
        lines.append(f"  stage: {item['current_stage']}")
        attention = item["attention"]
        if attention:
            where = f" at {attention['stage']}" if attention.get("stage") else ""
            lines.append(
                f"  attention: {attention['kind']}{where}: {attention['message']}"
            )
        stages = " ".join(f"{stage['id']}={stage['status']}" for stage in item["stages"])
        lines.append(f"  stages: {stages}")
        implementation = item.get("implementation")
        if isinstance(implementation, dict):
            line = (
                f"  implementation: {_safe_text(implementation.get('status') or 'unknown')}"
                f" verified={implementation.get('verified', 0)}/{implementation.get('total', 0)}"
            )
            problems = implementation.get("problems") or []
            if "integration" in implementation:
                line += (
                    f" integration={implementation['integration']}"
                    f" confirmation={implementation['confirmation']}"
                )
                if implementation.get("report"):
                    line += f" report={implementation['report']}"
            if problems:
                line += " problems: " + "; ".join(
                    _safe_text(problem) for problem in problems
                )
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
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planning_dir", type=Path, help="the .sek/planning directory")
    parser.add_argument("--json", action="store_true", dest="as_json", help="print JSON")
    args = parser.parse_args()

    if not args.planning_dir.is_dir():
        print(f"not a directory: {args.planning_dir}", file=sys.stderr)
        return 2
    data = collect(args.planning_dir)
    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(render_text(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
