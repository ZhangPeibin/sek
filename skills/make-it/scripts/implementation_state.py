#!/usr/bin/env python3
"""Read, validate, update, and resume separate implementation state.

State lives under ``metadata/implementation.json`` in a planning workspace and
never changes approved planning artifacts or their approval hashes.

Usage:
    python3 implementation_state.py <workspace> show
    python3 implementation_state.py <workspace> init
    python3 implementation_state.py <workspace> resume
    python3 implementation_state.py <workspace> set-phase T001 in-progress --agent build --model gpt-5
    python3 implementation_state.py <workspace> presented <report_sha256>
    python3 implementation_state.py <workspace> reject
    python3 implementation_state.py <workspace> confirm
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report import REPORT_PATH, report_is_linked

STATE_PATH = Path("metadata") / "implementation.json"
SCHEMA = 1
OVERALL_STATUSES = ("pending", "in-progress", "completed", "failed", "blocked")
TICKET_PHASES = ("pending", "in-progress", "verifying", "verified", "failed", "blocked")
EVENT_TYPES = (
    "workspace_start",
    "ticket_start",
    "verification_start",
    "verification_pass",
    "verification_retry",
    "verification_failure",
    "ticket_block",
    "ticket_pending_reset",
    "awaiting_confirmation",
    "report_confirmed",
    "report_rejected",
    "workspace_resume",
)
TICKET_TIMESTAMP_FIELDS = (
    "started_at",
    "verification_started_at",
    "finished_at",
    "updated_at",
)
DEFAULT_PHASE_EVENTS = {
    "pending": "ticket_pending_reset",
    "in-progress": "ticket_start",
    "verifying": "verification_start",
    "verified": "verification_pass",
    "failed": "verification_failure",
    "blocked": "ticket_block",
}
TICKET_RE = re.compile(r"\bT\d{3}\b")
_SENSITIVE_KEY = (
    r"(?:token|password|passwd|secret|api[_-]?key|authorization|密码|cookie"
    r"|session(?:[_-]?id)?|\bsid)"
)
SENSITIVE_EVIDENCE = re.compile(
    rf"""{_SENSITIVE_KEY}(?:\s*['"])?\s*[:=]"""
    # Whitespace separates values only for flags, not prose such as "Token rotation".
    rf"""|(?<![\w-])-{{1,2}}(?:[a-z0-9]+[-_])*{_SENSITIVE_KEY}['"]?\s+\S"""
    r"|bearer\s+|://[^/\s]+@|gh[pousr]_|github_pat_|-----BEGIN .*PRIVATE KEY",
    re.IGNORECASE,
)


class StateError(ValueError):
    """Invalid implementation state or transition."""


def validate_evidence(*values: str | None) -> None:
    for value in values:
        if value is not None and (
            not isinstance(value, str) or not value.strip() or len(value) > 2048
            or not value.isprintable() or SENSITIVE_EVIDENCE.search(value)
        ):
            raise StateError("invalid or sensitive actor or check")


REVIEW_STATUSES = ("passed", "failed", "not-entered")


def _validate_reviewers(reviewers: object, tickets: dict) -> None:
    if not isinstance(reviewers, list):
        raise StateError("invalid reviewer configuration")
    seen = set()
    for reviewer in reviewers:
        if not isinstance(reviewer, dict) or set(reviewer) != {"name", "ticket", "duty", "attempts"}:
            raise StateError("invalid reviewer configuration")
        name, ticket, duty = reviewer["name"], reviewer["ticket"], reviewer["duty"]
        validate_evidence(name, ticket, duty)
        if not name or not duty or (ticket is not None and ticket not in tickets):
            raise StateError("invalid reviewer name, duty or ticket")
        if (name, ticket) in seen:
            raise StateError("duplicate reviewer for this scope")
        seen.add((name, ticket))
        if not isinstance(reviewer["attempts"], list):
            raise StateError("invalid reviewer history")
        for attempt in reviewer["attempts"]:
            if (not isinstance(attempt, dict) or attempt.get("status") not in REVIEW_STATUSES
                    or set(attempt) - {"status", "actor", "note", "next_step"}):
                raise StateError("invalid review attempt")
            validate_evidence(attempt.get("actor"), attempt.get("note"), attempt.get("next_step"))
            if attempt["status"] == "not-entered" and attempt.get("actor"):
                raise StateError("an unstarted review cannot have an actor")


def _update_reviewer(state: dict, args: argparse.Namespace) -> None:
    name = (args.target or "").strip()
    reviewers = state.setdefault("reviewers", [])
    if args.implementation_check is not None:
        raise StateError("review commands do not accept implementation checks")
    if args.command == "configure-reviewer":
        if any(value is not None for value in (args.phase, args.agent, args.model, args.note, args.next_step)):
            raise StateError("configure-reviewer cannot record an attempt")
        reviewers.append({"name": name, "ticket": args.ticket, "duty": args.duty, "attempts": []})
        return
    if args.duty is not None or args.phase not in REVIEW_STATUSES:
        raise StateError("record-review requires a result of passed, failed or not-entered")
    validate_evidence(args.agent, args.model)
    for reviewer in reviewers:
        if reviewer["name"] == name and reviewer["ticket"] == args.ticket:
            attempt = {"status": args.phase, "actor": _agent_label(args.agent, args.model),
                       "note": args.note, "next_step": args.next_step}
            reviewer["attempts"].append({k: v for k, v in attempt.items() if v is not None})
            return
    raise StateError("reviewer not configured for this scope")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _valid_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _append_event(
    state: dict[str, Any],
    event_type: str,
    timestamp: str,
    *,
    ticket: str | None = None,
    attempt: int | None = None,
    commit: str | None = None,
    note: str | None = None,
    agent: str | None = None,
    model: str | None = None,
) -> None:
    if event_type not in EVENT_TYPES:
        raise StateError(f"invalid event type: {event_type}")
    events = state.get("events")
    if events is None:
        events = []
        state["events"] = events
    if not isinstance(events, list):
        raise StateError("implementation events must be a list")
    event: dict[str, Any] = {"type": event_type, "timestamp": timestamp}
    if ticket is not None:
        event["ticket"] = ticket
    if attempt is not None:
        event["attempt"] = attempt
    if commit is not None:
        event["commit"] = commit
    if note is not None:
        event["note"] = note
    if agent is not None:
        event["agent"] = agent
    if model is not None:
        event["model"] = model
    events.append(event)


def _clear_active_timing(entry: dict[str, Any], *, include_finished: bool) -> None:
    entry.pop("started_at", None)
    entry.pop("verification_started_at", None)
    if include_finished:
        entry.pop("finished_at", None)


def _activate_workspace(state: dict[str, Any], timestamp: str) -> None:
    if state.get("status") != "in-progress":
        return
    if state.get("started_at"):
        return
    state["started_at"] = timestamp
    _append_event(state, "workspace_start", timestamp)


def state_path(workspace: Path) -> Path:
    return Path(workspace) / STATE_PATH


def workspace_ticket_ids(workspace: Path) -> list[str]:
    ticket_dir = Path(workspace) / "tickets"
    ids: list[str] = []
    if ticket_dir.is_dir():
        for path in sorted(ticket_dir.glob("*.md")):
            match = TICKET_RE.search(path.name)
            if match:
                ids.append(match.group())
    return sorted(set(ids))


def new_state(ticket_ids: list[str]) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "status": "pending",
        "tickets": {
            ticket_id: {"status": "pending", "attempts": 0}
            for ticket_id in sorted(ticket_ids)
        },
        "events": [],
        "updated_at": _now(),
    }


def validate_state(state: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(state, dict):
        return ["implementation state root must be an object"]
    if state.get("schema") != SCHEMA:
        problems.append(f"unsupported implementation state schema: {state.get('schema')!r}")
    if state.get("status") not in OVERALL_STATUSES:
        problems.append(f"invalid implementation status: {state.get('status')!r}")
    digest = state.get("report_sha256")
    if digest is not None and (
        not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
    ):
        problems.append("invalid implementation report digest")
    started_at = state.get("started_at")
    if started_at is not None and not _valid_timestamp(started_at):
        problems.append(f"invalid implementation started_at: {started_at!r}")
    events = state.get("events")
    if events is not None:
        if not isinstance(events, list):
            problems.append("implementation events must be a list")
        else:
            for index, event in enumerate(events):
                if not isinstance(event, dict):
                    problems.append(
                        f"invalid implementation event at index {index}: must be an object"
                    )
                    continue
                event_type = event.get("type")
                if event_type not in EVENT_TYPES:
                    problems.append(
                        f"invalid implementation event type at index {index}: {event_type!r}"
                    )
                timestamp = event.get("timestamp")
                if not _valid_timestamp(timestamp):
                    problems.append(
                        f"invalid implementation event timestamp at index {index}: {timestamp!r}"
                    )
                ticket = event.get("ticket")
                if ticket is not None and (
                    not isinstance(ticket, str) or not TICKET_RE.fullmatch(ticket)
                ):
                    problems.append(
                        f"invalid implementation event ticket at index {index}: {ticket!r}"
                    )
                attempt = event.get("attempt")
                if attempt is not None and (
                    not isinstance(attempt, int)
                    or isinstance(attempt, bool)
                    or attempt < 0
                ):
                    problems.append(
                        f"invalid implementation event attempt at index {index}: {attempt!r}"
                    )
                for key in ("commit", "note", "agent", "model"):
                    value = event.get(key)
                    if value is not None and not isinstance(value, str):
                        problems.append(
                            f"invalid implementation event {key} at index {index}: {value!r}"
                        )
    tickets = state.get("tickets")
    if not isinstance(tickets, dict):
        problems.append("implementation tickets must be an object")
    else:
        try:
            _validate_reviewers(state.get("reviewers", []), tickets)
        except StateError as exc:
            problems.append(str(exc))
        for ticket_id, entry in tickets.items():
            if not isinstance(ticket_id, str) or not TICKET_RE.fullmatch(ticket_id):
                problems.append(f"invalid implementation ticket id: {ticket_id!r}")
                continue
            if not isinstance(entry, dict):
                problems.append(f"ticket {ticket_id} entry must be an object")
                continue
            if entry.get("status") not in TICKET_PHASES:
                problems.append(
                    f"invalid implementation phase for {ticket_id}: {entry.get('status')!r}"
                )
            attempts = entry.get("attempts", 0)
            if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 0:
                problems.append(f"invalid attempts for {ticket_id}: {attempts!r}")
            for field in TICKET_TIMESTAMP_FIELDS:
                value = entry.get(field)
                if value is not None and not _valid_timestamp(value):
                    problems.append(f"invalid {field} for {ticket_id}: {value!r}")
            try:
                validate_evidence(entry.get("commit"))
            except StateError:
                problems.append(f"invalid or sensitive commit for {ticket_id}")
            for field in ("implemented_by", "verified_by", "implementation_check"):
                value = entry.get(field)
                if value is not None and (
                    not isinstance(value, str) or not value.strip()
                ):
                    problems.append(f"invalid {field} for {ticket_id}")
    return problems


def load_state(workspace: Path) -> tuple[dict[str, Any] | None, list[str]]:
    path = state_path(workspace)
    if not path.is_file():
        return None, []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, [f"implementation state unreadable: {exc}"]
    problems = validate_state(data)
    if problems:
        return None, problems
    if data.get("events") is None:
        data["events"] = []
    return data, []


def save_state(workspace: Path, state: dict[str, Any]) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    updated = dict(state)
    updated["updated_at"] = _now()
    path = state_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(updated, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return updated


def ensure_state(workspace: Path, ticket_ids: list[str] | None = None) -> tuple[dict[str, Any], bool]:
    state, problems = load_state(workspace)
    if problems:
        raise StateError("; ".join(problems))
    if state is not None:
        return state, False
    ids = list(ticket_ids) if ticket_ids is not None else workspace_ticket_ids(workspace)
    state = save_state(workspace, new_state(ids))
    return state, True


def _all_verified(state: dict[str, Any]) -> bool:
    tickets = state["tickets"]
    return bool(tickets) and all(entry["status"] == "verified" for entry in tickets.values())


def _awaiting_confirmation(state: dict[str, Any]) -> bool:
    return (
        state["status"] == "in-progress"
        and state.get("awaiting_confirmation") is True
        and bool(state.get("report_sha256"))
        and _all_verified(state)
    )


def resume_state(state: dict[str, Any], ticket_ids: list[str] | None = None) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    resumed = json.loads(json.dumps(state))
    tickets = resumed["tickets"]
    existing_tickets = set(tickets)
    if ticket_ids is not None:
        for ticket_id in sorted(ticket_ids):
            tickets.setdefault(
                ticket_id, {"status": "pending", "attempts": 0}
            )
    now = _now()
    for ticket_id in sorted(tickets):
        entry = tickets[ticket_id]
        if entry.get("status") == "verified":
            continue
        entry["status"] = "pending"
        entry["attempts"] = 0
        for field in ("implemented_by", "verified_by", "implementation_check", "note"):
            entry.pop(field, None)
        _clear_active_timing(entry, include_finished=True)
        if ticket_id in existing_tickets:
            entry["updated_at"] = now
            _append_event(
                resumed,
                "ticket_pending_reset",
                now,
                ticket=ticket_id,
            )
    if _all_verified(resumed):
        events = resumed.get("events")
        if events and events[-1]["type"] == "report_rejected":
            return resumed
        # Older resumes wrote completed even when no report was confirmed.
        if (
            resumed["status"] == "completed"
            and not resumed.get("awaiting_confirmation")
            and events
            and events[-1]["type"] == "report_confirmed"
        ):
            return resumed
        resumed["awaiting_confirmation"] = _awaiting_confirmation(resumed)
        if resumed["status"] != "failed":
            resumed["status"] = "in-progress"
    else:
        resumed["awaiting_confirmation"] = False
        has_verified = any(entry["status"] == "verified" for entry in tickets.values())
        resumed["status"] = "in-progress" if has_verified else "pending"
    if not resumed["awaiting_confirmation"]:
        resumed.pop("report_sha256", None)
    _append_event(resumed, "workspace_resume", now)
    return resumed


def _agent_label(agent: str | None, model: str | None) -> str | None:
    agent_text = agent.strip() if isinstance(agent, str) else ""
    model_text = model.strip() if isinstance(model, str) else ""
    if agent_text and model_text:
        return f"{agent_text} / {model_text}"
    return agent_text or model_text or None


def set_ticket_phase(
    state: dict[str, Any],
    ticket_id: str,
    phase: str,
    *,
    commit: str | None = None,
    note: str | None = None,
    implementation_check: str | None = None,
    event_type: str | None = None,
    attempts: int | None = None,
    agent: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    if phase not in TICKET_PHASES:
        raise StateError(f"invalid ticket phase: {phase}")
    validate_evidence(commit, implementation_check, note, agent, model)
    if implementation_check is not None and phase != "verifying":
        raise StateError("--implementation-check requires a handoff to verifying")
    if event_type is not None and event_type not in EVENT_TYPES:
        raise StateError(f"invalid event type: {event_type}")
    if attempts is not None and (
        not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 0
    ):
        raise StateError(f"invalid attempts: {attempts!r}")
    if ticket_id not in state["tickets"]:
        raise StateError(f"unknown ticket: {ticket_id}")
    entry = state["tickets"][ticket_id]
    now = _now()
    state.pop("report_sha256", None)
    if "integration_report_sha256" in state:
        state["integration_report_sha256"] = None
    if state.get("awaiting_confirmation"):
        state["awaiting_confirmation"] = False
    if state["status"] == "completed":
        state["status"] = "in-progress"
    entry["status"] = phase
    entry["updated_at"] = now
    if phase == "in-progress" or (phase == "pending" and event_type != "verification_retry"):
        for field in ("implemented_by", "verified_by", "implementation_check"):
            entry.pop(field, None)
    if phase == "verifying":
        entry.pop("verified_by", None)
        if implementation_check:
            entry["implementation_check"] = implementation_check.strip()
    entry.pop("note", None)
    if commit is not None:
        entry["commit"] = commit
    if note is not None:
        entry["note"] = note
    if attempts is not None:
        entry["attempts"] = attempts
    elif phase == "pending":
        entry["attempts"] = 0
    agent_label = _agent_label(agent, model)
    if agent_label is not None:
        if phase == "in-progress":
            entry["implemented_by"] = agent_label
        elif phase in ("verifying", "verified", "failed") or event_type == "verification_retry":
            entry["verified_by"] = agent_label
    if phase == "in-progress":
        _clear_active_timing(entry, include_finished=True)
        entry["started_at"] = now
        state["status"] = "in-progress"
    elif phase == "verifying":
        entry["verification_started_at"] = now
        entry.pop("finished_at", None)
        state["status"] = "in-progress"
    elif phase == "verified":
        entry.pop("verification_started_at", None)
        entry["finished_at"] = now
        if state["status"] in ("pending", "in-progress"):
            state["status"] = "in-progress"
    elif phase == "failed":
        entry.pop("verification_started_at", None)
        entry["finished_at"] = now
        state["status"] = "failed"
    elif phase == "blocked":
        _clear_active_timing(entry, include_finished=False)
        state["status"] = "blocked"
    elif phase == "pending":
        _clear_active_timing(entry, include_finished=True)
        if state["status"] in ("failed", "blocked"):
            state["status"] = "in-progress"
    _activate_workspace(state, now)
    resolved_event = event_type or DEFAULT_PHASE_EVENTS[phase]
    event_attempt: int | None = None
    if resolved_event in (
        "ticket_start",
        "verification_start",
        "verification_pass",
        "verification_retry",
        "verification_failure",
    ):
        event_attempt = int(entry.get("attempts", 0))
    _append_event(
        state,
        resolved_event,
        now,
        ticket=ticket_id,
        attempt=event_attempt,
        commit=commit,
        note=note,
        agent=agent.strip() if isinstance(agent, str) and agent.strip() else None,
        model=model.strip() if isinstance(model, str) and model.strip() else None,
    )
    state.setdefault("updated_at", now)
    return state


def _current_report(state: dict[str, Any], workspace: Path | None) -> bool:
    if workspace is None or not state.get("report_sha256"):
        return False
    path = workspace / REPORT_PATH
    return (
        not report_is_linked(path)
        and path.is_file()
        and hashlib.sha256(path.read_bytes()).hexdigest() == state["report_sha256"]
        and set(workspace_ticket_ids(workspace)) <= state["tickets"].keys()
    )


def mark_awaiting_confirmation(
    state: dict[str, Any], workspace: Path, digest: str
) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    if (
        state["status"] != "in-progress"
        or not _all_verified(state)
        or state.get("report_sha256") != digest
        or not _current_report(state, workspace)
    ):
        raise StateError("no matching successful integration report to present")
    if not _awaiting_confirmation(state):
        state["awaiting_confirmation"] = True
        _append_event(state, "awaiting_confirmation", _now())
    return state


def confirm_report(
    state: dict[str, Any], workspace: Path | None = None
) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    if not _awaiting_confirmation(state):
        raise StateError("implementation report is not awaiting confirmation")
    if not _current_report(state, workspace):
        raise StateError("current implementation report missing or changed")
    state["status"] = "completed"
    state["awaiting_confirmation"] = False
    _append_event(state, "report_confirmed", _now())
    return state


def reject_report(state: dict[str, Any]) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    if not _awaiting_confirmation(state):
        raise StateError("implementation report is not awaiting confirmation")
    state["awaiting_confirmation"] = False
    state.pop("report_sha256", None)
    _append_event(state, "report_rejected", _now())
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "command",
        choices=("show", "init", "resume", "set-phase", "presented", "confirm", "reject",
                 "configure-reviewer", "record-review"),
    )
    parser.add_argument("target", nargs="?", help="ticket, report digest or reviewer role")
    parser.add_argument("--ticket", help="scope a specialist role to one ticket")
    parser.add_argument("--duty", help="specialist role responsibility")
    parser.add_argument("--next-step", help="follow-up for this review attempt")
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--agent", help="agent name that performed the phase transition")
    parser.add_argument("--model", help="model name that performed the phase transition")
    parser.add_argument("--implementation-check", help="implementer check result handed to verification")
    parser.add_argument("--note", help="check result or reason for this phase transition")
    args = parser.parse_args(argv)

    try:
        if args.command in ("configure-reviewer", "record-review"):
            state, problems = load_state(args.workspace)
            if problems:
                raise StateError("; ".join(problems))
            if state is None:
                state = new_state(workspace_ticket_ids(args.workspace))
            _update_reviewer(state, args)
            save_state(args.workspace, state)
            return 0
        if any(value is not None for value in (args.ticket, args.duty, args.next_step)):
            raise StateError("review options require configure-reviewer or record-review")
        if args.command == "init":
            state, created = ensure_state(args.workspace)
            print("initialized" if created else "exists")
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
        if args.command == "show":
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
        if args.command == "resume":
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            if state is None:
                state, _ = ensure_state(args.workspace)
            resumed = resume_state(state, workspace_ticket_ids(args.workspace))
            if _awaiting_confirmation(resumed) and not _current_report(resumed, args.workspace):
                resumed["awaiting_confirmation"] = False
                resumed.pop("report_sha256", None)
                print("current implementation report missing or changed", file=sys.stderr)
            resumed = save_state(args.workspace, resumed)
            print(json.dumps(resumed, indent=2, ensure_ascii=False))
            return 0
        if args.command == "set-phase":
            if not args.target or not args.phase:
                parser.error("set-phase requires ticket and phase")
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            if state is None:
                state = new_state(workspace_ticket_ids(args.workspace))
            set_ticket_phase(
                state,
                args.target,
                args.phase,
                implementation_check=args.implementation_check,
                note=args.note,
                agent=args.agent,
                model=args.model,
            )
            state = save_state(args.workspace, state)
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
        if args.command in ("presented", "confirm", "reject"):
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            if state is None:
                print("no implementation state", file=sys.stderr)
                return 2
            if args.command == "presented":
                mark_awaiting_confirmation(state, args.workspace, args.target)
            elif args.command == "reject":
                reject_report(state)
            else:
                confirm_report(state, args.workspace)
            state = save_state(args.workspace, state)
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
    except (OSError, StateError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
