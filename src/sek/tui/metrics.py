"""Pure progress and grouping helpers for the planning tracker TUI."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..status import ticket_phase, uses_implementation

DETAIL_TABS = {
    "overview": "概览", "tickets": "工单", "documents": "文档", "verification": "验证", "activity": "动态",
}
STAGE_DONE = {"approved", "verified"}
ACTIVE_TICKET_PHASES = ("in-progress", "verifying")
STALE_THRESHOLD = timedelta(minutes=10)
POLL_INTERVAL = timedelta(seconds=2)
RUN_LANES = (
    ("in-progress", "In Progress"),
    ("verifying", "Verifying"),
    ("ready", "Ready"),
    ("failed", "Failed / Retry"),
    ("blocked", "Blocked"),
    ("verified", "Verified"),
)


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


def display_percent(workspace: dict) -> int:
    """Return the dashboard percentage: verified tickets when tracked, else stages."""
    progress = implementation_progress(workspace)
    if progress is not None:
        verified, total = progress
        return round(verified * 100 / total) if total > 0 else 0
    return workspace_percent(workspace)


def feature_choices(workspace: dict) -> dict[str, dict]:
    features = workspace.get("features")
    if not isinstance(features, list):
        return {}
    entries = [f for f in features if isinstance(f, dict)
               and isinstance(f.get("id"), str) and f["id"].strip()]
    counts = Counter(f["id"] for f in entries)
    return {f["id"]: f for f in entries if counts[f["id"]] == 1}


def scoped_workspace(workspace: dict, feature_id: str | None) -> dict:
    """Keep the shared workflow, limiting ticket records to unambiguous owners."""
    if feature_id is None:
        return workspace
    choices = feature_choices(workspace)
    feature = choices.get(feature_id)
    if not feature:
        return workspace
    tickets = _tickets(workspace)
    counts = Counter(t["id"] for t in tickets)
    claims: dict[str, set[str]] = {}
    for key, entry in choices.items():
        if isinstance(entry.get("tickets"), list):
            for ticket_id in entry["tickets"]:
                if isinstance(ticket_id, str):
                    claims.setdefault(ticket_id, set()).add(key)
    owned = [t for t in tickets if counts[t["id"]] == 1
             and t.get("feature") == feature_id
             and claims.get(t["id"], {feature_id}) == {feature_id}]
    ids = {t["id"] for t in owned}
    conflict = any(t.get("feature") == feature_id and t["id"] not in ids for t in tickets)
    conflict |= any(feature_id in owners and key not in ids for key, owners in claims.items())
    execution = {}
    for key in ("events", "undated_events", "failed", "blocked"):
        field = "ticket" if key in ("events", "undated_events") else "id"
        execution[key] = []
        for entry in execution_tickets(workspace, key):
            ticket = entry.get(field)
            if isinstance(ticket, str) and ticket in ids:
                if entry.get("feature", feature_id) == feature_id:
                    execution[key].append(entry)
                else:
                    conflict = True
            elif entry.get("feature") == feature_id:
                if field == "ticket" and field not in entry:
                    execution[key].append(entry)
                else:
                    conflict = True
    next_id = (execution_summary(workspace) or {}).get("next")
    if isinstance(next_id, str) and next_id in ids:
        execution["next"] = next_id
    return dict(workspace, tickets=owned, execution=execution, selected_feature=feature,
                ownership_conflict=conflict or workspace.get("ownership_conflict"))


SHARED_DOCUMENTS = ("requirement-brief.md", "code-plan.md", "reports/consistency-report.md")


def workspace_documents(workspace: dict) -> list[str]:
    feature = workspace.get("selected_feature")
    ticket_ids = {ticket["id"] for ticket in _tickets(workspace)}
    owners = workspace.get("document_owners")
    paths = []
    for stage in _stages(workspace):
        if not isinstance(stage.get("artifacts"), list):
            continue
        for path in stage["artifacts"]:
            if not isinstance(path, str) or not path.strip():
                continue
            if feature and path not in SHARED_DOCUMENTS:
                # Older readers expose only the artifact name. Never let a declared
                # owner override a contradictory ticket or filename.
                spec = re.fullmatch(r"specs/(F-?\d+)(?:-[^/]*)?\.md", path)
                ticket = re.fullmatch(r"tickets/(T-?\d+)(?:-[^/]*)?\.md", path)
                if ticket and ticket[1] not in ticket_ids:
                    continue
                if spec and spec[1] != feature["id"]:
                    continue
                if isinstance(owners, dict):
                    if owners.get(path) != feature["id"]:
                        continue
                elif not spec and not ticket:
                    continue
            paths.append(path)
    return paths


def activity_events(workspace: dict) -> list[tuple[datetime | None, dict]]:
    events = execution_tickets(workspace, "events") + execution_tickets(workspace, "undated_events")
    rows = [(parse_time(event.get("timestamp")), event) for event in events]
    return sorted(rows, key=lambda row: (row[0] is not None, row[0]), reverse=True)


def workspace_tickets(workspace: dict) -> list[dict]:
    return _tickets(workspace)


IMPLEMENTATION_LABELS = {
    "pending": "Pending",
    "in-progress": "Developing",
    "verifying": "Verifying",
    "verified": "Verified",
    "failed": "Failed",
    "blocked": "Blocked",
    "unknown": "Unknown",
}

TICKET_STATUS_LABELS = {
    "pending": "Pending",
    "in-progress": "In progress",
    "done": "Done",
}

IMPLEMENTATION_PHASE_TITLES = {
    "pending": "Pending",
    "in-progress": "Development",
    "verifying": "Verification",
    "verified": "Verified",
    "failed": "Failed",
    "blocked": "Blocked",
    "unknown": "Unknown",
}


def ticket_status_label(ticket: dict, workspace: dict) -> str:
    phase = ticket_phase(ticket, workspace)
    if uses_implementation(workspace):
        return IMPLEMENTATION_LABELS.get(phase, "Unknown")
    return TICKET_STATUS_LABELS.get(phase, "Unknown")


def ticket_phase_title(ticket: dict, workspace: dict) -> str:
    phase = ticket_phase(ticket, workspace)
    if uses_implementation(workspace):
        return IMPLEMENTATION_PHASE_TITLES.get(phase, "Unknown")
    return TICKET_STATUS_LABELS.get(phase, "Unknown")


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


def has_retrying_work(workspace: dict) -> bool:
    return any(
        isinstance(entry.get("id"), str) and bool(entry["id"].strip())
        for entry in execution_tickets(workspace, "retrying")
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
    try:
        return moment.astimezone(timezone.utc)
    except OverflowError:
        return None


@dataclass(frozen=True)
class TicketTiming:
    implementation: int
    verification: int
    finished: datetime

    @property
    def total(self) -> int:
        return self.implementation + self.verification


def _ticket_timing(events: list[dict]) -> TicketTiming | None:
    """Only count complete attempts, never the wait between retries."""
    if not events or len(events) % 3:
        return None
    implementation = verification = 0
    previous = None
    for offset in range(0, len(events), 3):
        start, check, end = events[offset:offset + 3]
        outcome = "verification_pass" if offset + 3 == len(events) else "verification_retry"
        if (start.get("type"), check.get("type"), end.get("type")) != (
            "ticket_start", "verification_start", outcome
        ):
            return None
        began, verified, finished = (
            parse_time(row.get("timestamp")) for row in (start, check, end)
        )
        if not began or not verified or not finished or not began <= verified <= finished:
            return None
        if previous and began < previous:
            return None
        implementation += int((verified - began).total_seconds())
        verification += int((finished - verified).total_seconds())
        previous = finished
    return TicketTiming(implementation, verification, finished)


def ticket_timings(workspace: dict) -> dict[str, TicketTiming]:
    """Group by ticket within one workspace, preserving recorded event order."""
    history: dict[str, list[dict]] = {}
    for event in execution_tickets(workspace, "events"):
        key = event.get("ticket")
        if not isinstance(key, str):
            continue
        kind = event.get("type")
        if kind in ("ticket_pending_reset", "ticket_block", "verification_failure"):
            history.pop(key, None)
        elif kind in ("ticket_start", "verification_start", "verification_retry", "verification_pass"):
            history.setdefault(key, []).append(event)
    result = {}
    for ticket in _tickets(workspace):
        key = ticket["id"]
        if ticket_phase(ticket, workspace) != "verified":
            continue
        events = history.get(key, [])
        timing = _ticket_timing(events)
        retries = ticket.get("implementation_attempts")
        if timing and (retries is None or retries == len(events) // 3 - 1):
            result[key] = timing
    return result


def monitor_tickets(
    workspace: dict, by_time: bool, timings: dict[str, TicketTiming] | None = None
) -> list[dict]:
    tickets = sorted(_tickets(workspace), key=lambda t: t["id"])
    if by_time:
        recorded = ticket_timings(workspace) if timings is None else timings

        def duration(ticket: dict) -> int:
            timing = recorded.get(ticket["id"])
            return timing.total if timing else -1

        tickets.sort(key=duration, reverse=True)
    return tickets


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
    if has_retrying_work(workspace):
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


def _has_blocked_work(workspace: dict) -> bool:
    if execution_tickets(workspace, "blocked"):
        return True
    implementation = workspace.get("implementation")
    if isinstance(implementation, dict) and implementation.get("status") == "blocked":
        return True
    return any(
        ticket_phase(ticket, workspace) == "blocked" for ticket in _tickets(workspace)
    )


def _has_failed_work(workspace: dict) -> bool:
    if execution_tickets(workspace, "failed"):
        return True
    implementation = workspace.get("implementation")
    if isinstance(implementation, dict) and implementation.get("status") == "failed":
        return True
    return any(
        ticket_phase(ticket, workspace) == "failed" for ticket in _tickets(workspace)
    )


def workspace_activity_label(workspace: dict, now: object = None) -> str:
    """Return the short status word shown under a workspace in the sidebar."""
    if not isinstance(workspace, dict):
        return "Unknown"
    group = workspace_group(workspace, now)
    if group == "Invalid":
        return "Invalid"
    if group == "Done":
        return "Done"
    if group == "Awaiting approval":
        return "Awaiting"
    if group == "In progress":
        return "Active"
    attention = workspace.get("attention")
    kind = (
        str(attention.get("kind") or "")
        if isinstance(attention, dict)
        else ""
    )
    if kind == "stale":
        return "Stale"
    if kind == "verification":
        return "Failed"
    if kind == "invalid":
        return "Invalid"
    if _has_blocked_work(workspace):
        return "Blocked"
    if _has_failed_work(workspace):
        return "Failed"
    if has_retrying_work(workspace):
        return "Retrying"
    if now is not None and workspace_stale(workspace, now):
        return "Stale"
    implementation = workspace.get("implementation")
    if isinstance(implementation, dict):
        status = str(implementation.get("status") or "")
        if status == "unknown":
            return "Unknown"
    return "Attention"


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


def _int_value(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _text_value(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _timestamp_value(*values: object) -> str | None:
    for value in values:
        text = _text_value(value)
        if text is not None and parse_time(text) is not None:
            return text
    return None


def _execution_entries(workspace: dict, key: str) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    for item in execution_tickets(workspace, key):
        ticket_id = item.get("id")
        if isinstance(ticket_id, str) and ticket_id and ticket_id not in entries:
            entries[ticket_id] = item
    return entries


def _ready_ids(execution: dict | None) -> list[str]:
    if execution is None:
        return []
    raw = execution.get("ready")
    if not isinstance(raw, list):
        return []
    ready: list[str] = []
    for item in raw:
        if isinstance(item, str) and item and item not in ready:
            ready.append(item)
    return ready


def _next_id(execution: dict | None, ready: list[str]) -> str | None:
    if execution is not None:
        next_id = execution.get("next")
        if isinstance(next_id, str) and next_id:
            return next_id
    return ready[0] if ready else None


def _card_attempts(entry: dict, ticket: dict) -> int:
    attempts = _int_value(entry.get("attempts"))
    if attempts is None:
        attempts = _int_value(ticket.get("implementation_attempts"))
    if attempts is None or attempts < 0:
        return 0
    return attempts


def _card_commit(entry: dict, ticket: dict) -> str | None:
    return _text_value(entry.get("commit")) or _text_value(
        ticket.get("implementation_commit")
    )


def _card_ticket(workspace: dict) -> dict[str, dict]:
    tickets: dict[str, dict] = {}
    for ticket in _tickets(workspace):
        tickets.setdefault(ticket["id"], ticket)
    return tickets


def _planning_lane(phase: str, attempts: int) -> tuple[str, str]:
    if phase == "in-progress":
        return "in-progress", "in-progress"
    if phase == "verifying":
        return "verifying", "verifying"
    if phase == "failed":
        return "failed", "failed"
    if phase in ("blocked", "unknown"):
        return "blocked", phase
    if phase in ("verified", "done"):
        return "verified", phase
    if attempts > 0:
        return "failed", "retry"
    return "ready", "pending"


def run_lanes(workspace: dict) -> list[tuple[str, str, list[dict]]]:
    """Group a workspace's tickets into the six Run execution lanes."""
    if not isinstance(workspace, dict):
        return []
    execution = execution_summary(workspace)
    tickets = _card_ticket(workspace)
    summary_phase: dict[str, tuple[str, str]] = {}
    entries: dict[str, dict] = {}
    for key, lane, role in (
        ("developing", "in-progress", "in-progress"),
        ("verifying", "verifying", "verifying"),
        ("retrying", "failed", "retry"),
        ("failed", "failed", "failed"),
        ("blocked", "blocked", "blocked"),
    ):
        for ticket_id, entry in _execution_entries(workspace, key).items():
            summary_phase.setdefault(ticket_id, (lane, role))
            entries.setdefault(ticket_id, entry)
            tickets.setdefault(ticket_id, {})
    ready = _ready_ids(execution)
    for ticket_id in ready:
        tickets.setdefault(ticket_id, {})
    next_id = _next_id(execution, ready)
    ready_set = set(ready)
    implementation = uses_implementation(workspace)

    cards: dict[str, dict] = {}
    for ticket_id, ticket in tickets.items():
        entry = entries.get(ticket_id, {})
        attempts = _card_attempts(entry, ticket)
        raw_blockers = ticket.get("blocked_by")
        blockers = (
            [item for item in raw_blockers if isinstance(item, str) and item]
            if isinstance(raw_blockers, list)
            else []
        )
        if implementation:
            phase = ticket_phase(ticket, workspace)
        else:
            phase = str(ticket.get("status") or "pending")
        if ticket_id in summary_phase:
            lane, role = summary_phase[ticket_id]
        elif ticket_id in ready_set:
            if phase == "pending" and attempts > 0:
                lane, role = "failed", "retry"
            else:
                lane, role = "ready", "pending"
        else:
            lane, role = _planning_lane(phase, attempts)
        if lane == "ready":
            role = "pending"
        title = ticket.get("title")
        if not isinstance(title, str) or not title:
            title = entry.get("title") if isinstance(entry.get("title"), str) else ""
        cards[ticket_id] = {
            "id": ticket_id,
            "title": title,
            "phase": phase,
            "lane": lane,
            "role": role,
            "attempts": attempts,
            "commit": _card_commit(entry, ticket),
            "started_at": _timestamp_value(
                entry.get("started_at"),
                ticket.get("implementation_started_at"),
            ),
            "verification_started_at": _timestamp_value(
                entry.get("verification_started_at"),
                ticket.get("implementation_verification_started_at"),
            ),
            "finished_at": _timestamp_value(
                entry.get("finished_at"),
                ticket.get("implementation_finished_at"),
            ),
            "blocked_by": blockers,
            "waiting_on": [],
        }

    completed = {
        ticket_id for ticket_id, card in cards.items() if card["lane"] == "verified"
    }
    for ticket_id, card in cards.items():
        if card["lane"] != "ready":
            continue
        waiting_on = [
            blocker for blocker in card["blocked_by"] if blocker not in completed
        ]
        if waiting_on:
            card["role"] = "waiting"
            card["waiting_on"] = waiting_on
        elif ticket_id in ready_set:
            card["role"] = "next" if ticket_id == next_id else "ready"
        else:
            card["role"] = "pending"

    grouped: dict[str, list[dict]] = {lane: [] for lane, _ in RUN_LANES}
    for ticket_id in sorted(cards):
        card = cards[ticket_id]
        grouped[card["lane"]].append(card)
    return [
        (lane, "Done" if lane == "verified" and not implementation else label, grouped[lane])
        for lane, label in RUN_LANES
    ]


FLOW_PHASE_ROLES = {
    "in-progress": "now",
    "verifying": "verifying",
    "verified": "verified",
    "failed": "failed",
    "blocked": "blocked",
}


def flow_roles(workspace: dict) -> dict[str, str] | None:
    """Map ticket ids to Flow display roles from the status execution summary.

    Returns ``None`` when the workspace has no execution summary so planning-only
    Flow rendering stays unchanged.
    """
    execution = execution_summary(workspace)
    if execution is None:
        return None
    by_id = _card_ticket(workspace)
    phases = {
        ticket_id: ticket_phase(ticket, workspace)
        for ticket_id, ticket in by_id.items()
    }
    roles: dict[str, str] = {}
    for ticket_id, phase in phases.items():
        role = FLOW_PHASE_ROLES.get(phase)
        if role is not None:
            roles[ticket_id] = role
    for key, role in (
        ("developing", "now"),
        ("verifying", "verifying"),
        ("retrying", "retry"),
        ("failed", "failed"),
        ("blocked", "blocked"),
    ):
        for entry in execution_tickets(workspace, key):
            ticket_id = entry.get("id")
            if isinstance(ticket_id, str) and ticket_id:
                roles[ticket_id] = role

    ready_ids = _ready_ids(execution)
    ready_set = set(ready_ids)
    next_id = execution.get("next")
    if not isinstance(next_id, str) or next_id not in ready_set:
        next_id = ready_ids[0] if ready_ids else None
    verified_ids = {
        ticket_id
        for ticket_id, phase in phases.items()
        if phase in ("verified", "done")
    }
    for ticket_id, ticket in by_id.items():
        if ticket_id in roles or phases[ticket_id] != "pending":
            continue
        if _card_attempts({}, ticket) > 0:
            roles[ticket_id] = "retry"
            continue
        raw_blockers = ticket.get("blocked_by")
        blockers = (
            [item for item in raw_blockers if isinstance(item, str) and item]
            if isinstance(raw_blockers, list)
            else []
        )
        if any(blocker not in verified_ids for blocker in blockers):
            roles[ticket_id] = "waiting"
            continue
        if ticket_id in ready_set:
            roles[ticket_id] = "next" if ticket_id == next_id else "ready"
            continue
        roles[ticket_id] = "pending"
    return roles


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


def specialist_results(workspace: dict) -> Counter[str]:
    """Count each configured review once, using only its latest decision."""
    implementation = workspace.get("implementation") or {}
    results: Counter[str] = Counter()
    for review in implementation.get("reviewers", []):
        attempts = review["attempts"]
        results[attempts[-1]["status"] if attempts else "unknown"] += 1
    return results


def delivery_label(workspace: dict, now: object = None) -> str:
    implementation = workspace.get("implementation") or {}
    if implementation.get("integration") == "failed":
        return "集成失败"
    if implementation.get("confirmation") == "unknown":
        return "未记录"
    group = workspace_group(workspace, now)
    if group == "Done" and not implementation:
        return "规划完成"
    if group == "Done" and implementation:
        if implementation.get("confirmation", "confirmed") != "confirmed":
            return "待确认"
    return {
        "Done": "已完成",
        "In progress": "进行中",
        "Awaiting approval": "待确认",
        "Invalid": "记录无效",
        "Needs attention": "需关注",
    }[group]


def dashboard_blocker(workspaces: list[dict]) -> dict | None:
    """Prefer a recorded failure over a pending approval or an idle workspace."""
    for item in workspaces:
        implementation = item.get("implementation") or {}
        attention = item.get("attention") or {}
        if (
            implementation.get("integration") == "failed"
            or implementation.get("status") in ("failed", "blocked", "unknown")
            or has_failed_or_blocked_work(item)
            or item.get("status") in ("invalid", "invalid-done")
            or (attention and attention.get("kind") != "approval")
        ):
            return item
    return next((item for item in workspaces if item.get("attention")
                 or awaiting_confirmation(item)), None)
