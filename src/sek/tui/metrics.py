"""Pure progress and grouping helpers for the planning tracker TUI."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

STAGE_DONE = {"approved", "verified"}
ACTIVE_TICKET_PHASES = ("in-progress", "verifying")
STALE_THRESHOLD = timedelta(minutes=10)
POLL_INTERVAL = timedelta(seconds=2)
TICKET_COLUMNS = (
    ("pending", "Pending"),
    ("in-progress", "In Progress"),
    ("done", "Done"),
)
IMPLEMENTATION_COLUMNS = (
    ("pending", "Pending"),
    ("in-progress", "In Progress"),
    ("verified", "Verified"),
    ("failed", "Failed"),
    ("blocked", "Blocked"),
)


def uses_implementation(workspace: dict) -> bool:
    return isinstance(workspace, dict) and isinstance(
        workspace.get("implementation"), dict
    )


def ticket_phase(ticket: dict, workspace: dict | None = None) -> str:
    if workspace is not None and uses_implementation(workspace):
        phase = ticket.get("implementation") if isinstance(ticket, dict) else None
        if isinstance(phase, str) and phase:
            return phase
    if isinstance(ticket, dict):
        return str(ticket.get("status") or "pending")
    return "pending"


def _tickets(workspace: dict) -> list[dict]:
    entries = workspace.get("tickets") if isinstance(workspace, dict) else None
    if not isinstance(entries, list):
        return []
    return [
        item
        for item in entries
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
    ]


def _stages(workspace: dict) -> list[dict]:
    entries = workspace.get("stages") if isinstance(workspace, dict) else None
    if not isinstance(entries, list):
        return []
    return [
        item
        for item in entries
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]


def stage_counts(workspace: dict) -> tuple[int, int]:
    stages = _stages(workspace)
    completed = sum(
        1
        for stage in stages
        if str(stage.get("status") or "") in STAGE_DONE
    )
    return completed, len(stages)


def workspace_percent(workspace: dict) -> int:
    completed, total = stage_counts(workspace)
    if total:
        return round(completed * 100 / total)
    return 100 if str(workspace.get("status") or "") == "done" else 0


def overall_percent(data: dict) -> int:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return 0
    entries = [item for item in workspaces if isinstance(item, dict)]
    if not entries:
        return 0
    total = sum(workspace_percent(item) for item in entries)
    return round(total / len(entries))


def ordered_workspaces(data: dict) -> list[dict]:
    raw = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    entries = [item for item in raw if isinstance(item, dict)]
    return sorted(
        entries,
        key=lambda item: str(item.get("updated_at") or ""),
        reverse=True,
    )


SIDEBAR_GROUP_ORDER = (
    "Invalid",
    "Needs attention",
    "Awaiting approval",
    "In progress",
    "Done",
)
PRIORITY_GROUP_ORDER = SIDEBAR_GROUP_ORDER


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def execution_summary(workspace: dict) -> dict | None:
    execution = workspace.get("execution") if isinstance(workspace, dict) else None
    return execution if isinstance(execution, dict) else None


def execution_tickets(workspace: dict, key: str) -> list[dict]:
    execution = execution_summary(workspace)
    if execution is None:
        return []
    entries = execution.get(key)
    if not isinstance(entries, list):
        return []
    return [item for item in entries if isinstance(item, dict)]


def implementation_progress(workspace: dict) -> tuple[int, int] | None:
    if not uses_implementation(workspace):
        return None
    implementation = workspace.get("implementation")
    assert isinstance(implementation, dict)
    verified = implementation.get("verified")
    total = implementation.get("total")
    if _is_int(verified) and _is_int(total):
        return verified, total
    tickets = _tickets(workspace)
    verified_count = sum(
        1 for ticket in tickets if ticket_phase(ticket, workspace) == "verified"
    )
    return verified_count, len(tickets)


def awaiting_confirmation(workspace: dict) -> bool:
    implementation = workspace.get("implementation")
    if isinstance(implementation, dict) and implementation.get("awaiting_confirmation") is True:
        return True
    execution = execution_summary(workspace)
    return bool(execution and execution.get("awaiting_confirmation") is True)


def next_ready_ticket(workspace: dict) -> str | None:
    execution = execution_summary(workspace)
    if execution is None:
        return None
    next_id = execution.get("next")
    if isinstance(next_id, str) and next_id:
        return next_id
    ready = execution.get("ready")
    if isinstance(ready, list):
        for item in ready:
            if isinstance(item, str) and item:
                return item
    return None


def has_failed_or_blocked_work(workspace: dict) -> bool:
    if execution_tickets(workspace, "failed") or execution_tickets(workspace, "blocked"):
        return True
    if not uses_implementation(workspace):
        return False
    return any(
        ticket_phase(ticket, workspace) in ("failed", "blocked")
        for ticket in _tickets(workspace)
    )


def execution_counts(data: dict) -> dict[str, int]:
    counts = {"developing": 0, "verifying": 0, "failed": 0, "blocked": 0, "retrying": 0}
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return counts
    for workspace in workspaces:
        if not isinstance(workspace, dict):
            continue
        for key in counts:
            counts[key] += len(execution_tickets(workspace, key))
    return counts


def parse_time(value: object) -> datetime | None:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str) and value.strip():
        try:
            moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def workspace_active(workspace: dict) -> bool:
    if not isinstance(workspace, dict):
        return False
    implementation = workspace.get("implementation")
    if isinstance(implementation, dict) and implementation.get("status") == "in-progress":
        return True
    for key in ("developing", "verifying"):
        if any(
            isinstance(entry.get("id"), str) and entry["id"]
            for entry in execution_tickets(workspace, key)
        ):
            return True
    for ticket in _tickets(workspace):
        phase = ticket.get("implementation")
        if isinstance(phase, str) and phase in ACTIVE_TICKET_PHASES:
            return True
    return False


def has_active_execution(data: dict) -> bool:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return False
    return any(workspace_active(item) for item in workspaces)


def _stale_candidates(workspace: dict) -> list[tuple[str, object]]:
    updates: dict[str, object] = {}
    for key in ("developing", "verifying"):
        for entry in execution_tickets(workspace, key):
            ticket_id = entry.get("id")
            if isinstance(ticket_id, str) and ticket_id:
                updates.setdefault(ticket_id, entry.get("updated_at"))
    for ticket in _tickets(workspace):
        phase = ticket.get("implementation")
        if not isinstance(phase, str) or phase not in ACTIVE_TICKET_PHASES:
            continue
        ticket_id = ticket["id"]
        updated = ticket.get("implementation_updated_at")
        if updated is not None or ticket_id not in updates:
            updates[ticket_id] = updated
    return list(updates.items())


def stale_ticket_ids(workspace: dict, now: object = None) -> list[str]:
    moment = parse_time(now)
    if moment is None:
        return []
    stale: list[str] = []
    for ticket_id, updated in _stale_candidates(workspace):
        stamp = parse_time(updated)
        if stamp is None:
            continue
        if moment - stamp >= STALE_THRESHOLD:
            stale.append(ticket_id)
    return stale


def workspace_stale(workspace: dict, now: object = None) -> bool:
    if not isinstance(workspace, dict):
        return False
    return bool(stale_ticket_ids(workspace, now))


def stale_ticket_count(data: dict, now: object = None) -> int:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return 0
    return sum(
        len(stale_ticket_ids(item, now))
        for item in workspaces
        if isinstance(item, dict)
    )


def workspace_group(workspace: dict, now: object = None) -> str:
    status = str(workspace.get("status") or "")
    attention = workspace.get("attention")
    attention_kind = (
        str(attention.get("kind") or "attention")
        if isinstance(attention, dict)
        else None
    )
    if status in ("invalid", "invalid-done"):
        return "Invalid"
    if attention_kind is not None and attention_kind != "approval":
        return "Needs attention"
    if now is not None and workspace_stale(workspace, now):
        return "Needs attention"
    if uses_implementation(workspace):
        implementation = workspace.get("implementation")
        assert isinstance(implementation, dict)
        impl_status = str(implementation.get("status") or "unknown")
        problems = implementation.get("problems")
        if (
            impl_status in ("failed", "blocked", "unknown")
            or (isinstance(problems, list) and any(problems))
            or has_failed_or_blocked_work(workspace)
        ):
            return "Needs attention"
        if attention_kind == "approval" or awaiting_confirmation(workspace):
            return "Awaiting approval"
        if impl_status == "completed":
            return "Done" if status == "done" else "In progress"
        return "In progress"
    if attention_kind == "approval":
        return "Awaiting approval"
    if status == "done":
        return "Done"
    return "In progress"


def sidebar_workspaces(data: dict, now: object = None) -> list[dict]:
    """Return workspaces in the shared priority order used by sidebar and Portfolio."""
    return sorted(
        ordered_workspaces(data),
        key=lambda item: SIDEBAR_GROUP_ORDER.index(workspace_group(item, now)),
    )


def priority_workspaces(data: dict, now: object = None) -> list[dict]:
    return sidebar_workspaces(data, now)


def ticket_counts(workspace: dict) -> dict[str, int]:
    implementation = uses_implementation(workspace)
    counts = {"total": 0, "pending": 0, "in-progress": 0, "done": 0}
    if implementation:
        counts.update({"verified": 0, "failed": 0, "blocked": 0})
    for ticket in _tickets(workspace):
        counts["total"] += 1
        status = (
            ticket_phase(ticket, workspace)
            if implementation
            else str(ticket.get("status") or "")
        )
        if status in counts and status != "total":
            counts[status] += 1
        if implementation and status == "verified":
            counts["done"] += 1
    return counts


def acceptance_percent(ticket: dict) -> int | None:
    acceptance = ticket.get("acceptance") if isinstance(ticket, dict) else None
    if not isinstance(acceptance, dict):
        return None
    checked = acceptance.get("checked")
    total = acceptance.get("total")
    if (
        not isinstance(checked, int)
        or isinstance(checked, bool)
        or not isinstance(total, int)
        or isinstance(total, bool)
        or total <= 0
    ):
        return None
    clamped = max(0, min(checked, total))
    return round(clamped * 100 / total)


def ticket_columns(workspace: dict) -> list[tuple[str, str, list[dict]]]:
    tickets = _tickets(workspace)
    definitions = (
        IMPLEMENTATION_COLUMNS
        if uses_implementation(workspace)
        else TICKET_COLUMNS
    )
    known = {status for status, _ in definitions}
    columns: list[tuple[str, str, list[dict]]] = [
        (status, label, []) for status, label in definitions
    ]
    extras: dict[str, list[dict]] = {}
    for ticket in tickets:
        status = ticket_phase(ticket, workspace)
        if status in known:
            for index, (column_status, _, items) in enumerate(columns):
                if column_status == status:
                    items.append(ticket)
                    break
        else:
            extras.setdefault(status, []).append(ticket)
    for status in sorted(extras):
        label = status.replace("-", " ").title()
        columns.append((status, label, extras[status]))
    return columns


def feature_implementation(
    workspace: dict, ticket_ids: list[str]
) -> dict | None:
    if not uses_implementation(workspace):
        return None
    tickets = {ticket["id"]: ticket for ticket in _tickets(workspace)}
    known = [tickets[item] for item in ticket_ids if item in tickets]
    phases = [ticket_phase(ticket, workspace) for ticket in known]
    total = len(known)
    verified = sum(1 for phase in phases if phase == "verified")
    failed = sum(1 for phase in phases if phase == "failed")
    blocked = sum(1 for phase in phases if phase == "blocked")
    pending = sum(1 for phase in phases if phase == "pending")
    in_progress = sum(1 for phase in phases if phase == "in-progress")
    summary = workspace.get("implementation") or {}
    overall = str(summary.get("status") or "unknown")
    if overall == "unknown" or any(phase == "unknown" for phase in phases):
        status = "unknown"
    elif summary.get("awaiting_confirmation") and total and verified == total:
        status = "awaiting-confirmation"
    elif total and verified == total:
        status = "completed" if overall == "completed" else "verified"
    elif failed:
        status = "failed"
    elif blocked:
        status = "blocked"
    elif in_progress or verified:
        status = "in-progress"
    else:
        status = "pending"
    return {
        "status": status,
        "verified": verified,
        "failed": failed,
        "blocked": blocked,
        "pending": pending,
        "in_progress": in_progress,
        "total": total,
    }


def features_with_progress(workspace: dict) -> list[dict]:
    features = workspace.get("features") if isinstance(workspace, dict) else None
    if not isinstance(features, list):
        return []
    tickets = {ticket["id"]: ticket for ticket in _tickets(workspace)}
    result: list[dict] = []
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(feature.get("id"), str):
            continue
        ticket_ids = [
            item for item in feature.get("tickets") or [] if isinstance(item, str)
        ]
        known = [tickets[item] for item in ticket_ids if item in tickets]
        done = sum(1 for ticket in known if str(ticket.get("status")) == "done")
        entry = {
            "id": feature["id"],
            "title": str(feature.get("title") or ""),
            "spec_ready": bool(feature.get("spec_ready")),
            "done": done,
            "total": len(known),
        }
        flow = feature_implementation(workspace, ticket_ids)
        if flow is not None:
            entry["done"] = flow["verified"]
            entry["implementation"] = flow["status"]
            entry["verified"] = flow["verified"]
            entry["failed"] = flow["failed"]
            entry["blocked"] = flow["blocked"]
        result.append(entry)
    return result
