#!/usr/bin/env python3
"""Read, validate, update, and resume separate implementation state.

State lives under ``metadata/implementation.json`` in a planning workspace and
never changes approved planning artifacts or their approval hashes.

Usage:
    python3 implementation_state.py <workspace> show
    python3 implementation_state.py <workspace> init
    python3 implementation_state.py <workspace> resume
    python3 implementation_state.py <workspace> set-phase T001 in-progress
    python3 implementation_state.py <workspace> confirm
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE_PATH = Path("metadata") / "implementation.json"
SCHEMA = 1
OVERALL_STATUSES = ("pending", "in-progress", "completed", "failed", "blocked")
TICKET_PHASES = ("pending", "in-progress", "verified", "failed", "blocked")
TICKET_RE = re.compile(r"\bT\d{3}\b")


class StateError(ValueError):
    """Invalid implementation state or transition."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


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
    tickets = state.get("tickets")
    if not isinstance(tickets, dict):
        problems.append("implementation tickets must be an object")
    else:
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
    return data, []


def save_state(workspace: Path, state: dict[str, Any]) -> None:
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


def ensure_state(workspace: Path, ticket_ids: list[str] | None = None) -> tuple[dict[str, Any], bool]:
    state, problems = load_state(workspace)
    if problems:
        raise StateError("; ".join(problems))
    if state is not None:
        return state, False
    ids = list(ticket_ids) if ticket_ids is not None else workspace_ticket_ids(workspace)
    state = new_state(ids)
    save_state(workspace, state)
    return state, True


def resume_state(state: dict[str, Any], ticket_ids: list[str] | None = None) -> dict[str, Any]:
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    resumed = json.loads(json.dumps(state))
    tickets = resumed["tickets"]
    if ticket_ids is not None:
        for ticket_id in sorted(ticket_ids):
            tickets.setdefault(
                ticket_id, {"status": "pending", "attempts": 0}
            )
    for entry in tickets.values():
        if entry.get("status") != "verified":
            entry["status"] = "pending"
            entry["attempts"] = 0
    statuses = [entry.get("status") for entry in tickets.values()]
    resumed["awaiting_confirmation"] = False
    if statuses and all(status == "verified" for status in statuses):
        resumed["status"] = "completed"
    elif any(status == "verified" for status in statuses):
        resumed["status"] = "in-progress"
    else:
        resumed["status"] = "pending"
    return resumed


def set_ticket_phase(
    state: dict[str, Any],
    ticket_id: str,
    phase: str,
    *,
    commit: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    if phase not in TICKET_PHASES:
        raise StateError(f"invalid ticket phase: {phase}")
    if ticket_id not in state["tickets"]:
        raise StateError(f"unknown ticket: {ticket_id}")
    entry = state["tickets"][ticket_id]
    entry["status"] = phase
    if commit is not None:
        entry["commit"] = commit
    if note is not None:
        entry["note"] = note
    if phase == "in-progress":
        state["status"] = "in-progress"
    elif phase == "failed":
        state["status"] = "failed"
    elif phase == "blocked":
        state["status"] = "blocked"
    elif phase == "verified" and state["status"] in ("pending", "in-progress"):
        state["status"] = "in-progress"
    elif phase == "pending" and state["status"] in ("failed", "blocked"):
        state["status"] = "in-progress"
    state.setdefault("updated_at", _now())
    return state


def mark_awaiting_confirmation(state: dict[str, Any]) -> dict[str, Any]:
    statuses = [entry.get("status") for entry in state["tickets"].values()]
    if not statuses or any(status != "verified" for status in statuses):
        raise StateError("all tickets must be verified before final confirmation")
    state["status"] = "in-progress"
    state["awaiting_confirmation"] = True
    return state


def confirm_report(state: dict[str, Any]) -> dict[str, Any]:
    if not state.get("awaiting_confirmation") and not all(
        entry.get("status") == "verified" for entry in state["tickets"].values()
    ):
        raise StateError("implementation report is not awaiting confirmation")
    state["status"] = "completed"
    state["awaiting_confirmation"] = False
    return state


def reject_report(state: dict[str, Any]) -> dict[str, Any]:
    state["awaiting_confirmation"] = False
    if state.get("status") != "completed":
        state["status"] = "in-progress"
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "command",
        choices=("show", "init", "resume", "set-phase", "confirm"),
    )
    parser.add_argument("ticket", nargs="?")
    parser.add_argument("phase", nargs="?")
    args = parser.parse_args(argv)

    try:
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
            save_state(args.workspace, resumed)
            print(json.dumps(resumed, indent=2, ensure_ascii=False))
            return 0
        if args.command == "set-phase":
            if not args.ticket or not args.phase:
                parser.error("set-phase requires ticket and phase")
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            if state is None:
                state, _ = ensure_state(args.workspace)
            set_ticket_phase(state, args.ticket, args.phase)
            save_state(args.workspace, state)
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
        if args.command == "confirm":
            state, problems = load_state(args.workspace)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 2
            if state is None:
                print("no implementation state", file=sys.stderr)
                return 2
            if not state.get("awaiting_confirmation"):
                mark_awaiting_confirmation(state)
            confirm_report(state)
            save_state(args.workspace, state)
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return 0
    except (OSError, StateError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
