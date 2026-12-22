#!/usr/bin/env python3
"""Pure coordinator rules and transition helpers for the implement workflow."""

from __future__ import annotations

import copy
from typing import Any

from implementation_state import (
    StateError,
    TICKET_PHASES,
    confirm_report as confirm_report_state,
    mark_awaiting_confirmation,
    reject_report as reject_report_state,
    set_ticket_phase,
    validate_state,
)


def ready_tickets(tickets: list[dict], phases: dict[str, str]) -> list[str]:
    """Return pending-ready ticket ids in deterministic ticket-id order."""
    ready: list[str] = []
    for entry in sorted(tickets, key=lambda item: str(item.get("id") or "")):
        ticket_id = str(entry.get("id") or "")
        if not ticket_id or phases.get(ticket_id) == "verified":
            continue
        if all(
            phases.get(str(blocker)) == "verified"
            for blocker in entry.get("blocked_by") or []
        ):
            ready.append(ticket_id)
    return ready


def next_ticket(tickets: list[dict], phases: dict[str, str]) -> str | None:
    ready = ready_tickets(tickets, phases)
    return ready[0] if ready else None


def phases_from_state(state: dict[str, Any]) -> dict[str, str]:
    return {
        ticket_id: str(entry.get("status") or "pending")
        for ticket_id, entry in state.get("tickets", {}).items()
    }


def mark_ticket_in_progress(
    state: dict[str, Any],
    ticket_id: str,
    *,
    agent: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    return set_ticket_phase(
        state, ticket_id, "in-progress", agent=agent, model=model
    )


def mark_ticket_verifying(
    state: dict[str, Any],
    ticket_id: str,
    *,
    agent: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    return set_ticket_phase(
        state, ticket_id, "verifying", agent=agent, model=model
    )


def apply_ticket_verification(
    state: dict[str, Any],
    ticket_id: str,
    passed: bool,
    *,
    commit: str | None = None,
    note: str | None = None,
    agent: str | None = None,
    model: str | None = None,
) -> str:
    """Apply one verification result, returning verified/retry/failed."""
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    if ticket_id not in state["tickets"]:
        raise StateError(f"unknown ticket: {ticket_id}")
    entry = state["tickets"][ticket_id]
    if entry.get("status") != "verifying":
        mark_ticket_verifying(state, ticket_id, agent=agent, model=model)
    if passed:
        set_ticket_phase(
            state,
            ticket_id,
            "verified",
            commit=commit,
            note=note,
            agent=agent,
            model=model,
        )
        return "verified"
    attempts = int(entry.get("attempts", 0))
    if attempts < 1:
        set_ticket_phase(
            state,
            ticket_id,
            "pending",
            note=note,
            event_type="verification_retry",
            attempts=attempts + 1,
            agent=agent,
            model=model,
        )
        state["status"] = "in-progress"
        return "retry"
    set_ticket_phase(
        state,
        ticket_id,
        "failed",
        note=note,
        agent=agent,
        model=model,
    )
    state["status"] = "failed"
    return "failed"


def mark_ticket_blocked(
    state: dict[str, Any], ticket_id: str, *, note: str | None = None
) -> dict[str, Any]:
    return set_ticket_phase(state, ticket_id, "blocked", note=note)


def apply_final_verification(state: dict[str, Any], passed: bool) -> str:
    if not passed:
        state["status"] = "failed"
        state["awaiting_confirmation"] = False
        return "failed"
    try:
        mark_awaiting_confirmation(state)
    except StateError:
        state["status"] = "failed"
        state["awaiting_confirmation"] = False
        return "failed"
    return "awaiting-confirmation"


def confirm_report(state: dict[str, Any]) -> dict[str, Any]:
    if not state.get("awaiting_confirmation"):
        raise StateError("report is not awaiting confirmation")
    return confirm_report_state(state)


def reject_report(state: dict[str, Any]) -> dict[str, Any]:
    return reject_report_state(state)


def clone_state(state: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(state)


def phases_after_resume(state: dict[str, Any]) -> dict[str, str]:
    """Phases used for scheduling after resume resets retryable states."""
    return {
        ticket_id: ("verified" if entry.get("status") == "verified" else "pending")
        for ticket_id, entry in state.get("tickets", {}).items()
    }
