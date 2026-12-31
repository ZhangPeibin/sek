#!/usr/bin/env python3
"""Coordinator rules and transition helpers for the implement workflow."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any
from uuid import uuid4

import report

from implementation_state import (
    StateError,
    confirm_report as confirm_report_state,
    reject_report as reject_report_state,
    save_state,
    set_ticket_phase,
    validate_evidence,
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
    implementation_check: str | None = None,
) -> dict[str, Any]:
    return set_ticket_phase(
        state, ticket_id, "verifying", agent=agent, model=model,
        implementation_check=implementation_check,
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


def apply_final_verification(
    state: dict[str, Any],
    *,
    workspace: Path,
    required_checks: list[str],
    verification: dict[str, list[str]],
    review: str | None,
    changed_files: list[str],
    blockers: list[str] | None = None,
    limitations: list[str] | None = None,
    integration_actor: str | None = None,
    next_step: str | None = None,
) -> str:
    """Save this run before the coordinator presents it to the user."""
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    events = state.get("events") or []
    if (
        state["status"] not in ("failed", "in-progress")
        or state.get("awaiting_confirmation")
        or (events and events[-1]["type"] == "report_rejected")
        or not state["tickets"]
        or any(entry["status"] != "verified" for entry in state["tickets"].values())
    ):
        raise StateError("workspace is not ready for integration")

    # Fail closed even if rendering or writing the new report is interrupted.
    state.update(status="failed", awaiting_confirmation=False)
    state.pop("report_sha256", None)
    state["integration_report_sha256"] = None
    save_state(workspace, state)
    validate_evidence(workspace.name, integration_actor, next_step, review or None)
    if not isinstance(verification, dict):
        raise StateError("invalid project check results")
    commits = [entry["commit"] for entry in state["tickets"].values() if entry.get("commit")]
    for values in (required_checks, changed_files, blockers or [], limitations or []):
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
            raise StateError("invalid integration report entries")
        validate_evidence(*values)
    outcomes = {"passed": [], "failed": [], "not_run": []}
    for key, checks in verification.items():
        if key not in outcomes or not isinstance(checks, list) or any(
            not isinstance(check, str) or not check.strip() for check in checks
        ):
            raise StateError("invalid project check results")
        validate_evidence(*checks)
        outcomes[key].extend(checks)
    if not required_checks:
        outcomes["not_run"].append("project full checks: required commands unknown")
    for command in required_checks:
        if command in outcomes["passed"]:
            continue
        if not any(
            item == command or item.startswith(f"{command}: ")
            for item in outcomes["failed"] + outcomes["not_run"]
        ):
            outcomes["not_run"].append(f"{command}: no result supplied")
    if review == "passed":
        outcomes["passed"].append("aggregate diff review")
    elif isinstance(review, str) and review.strip():
        outcomes["failed"].append(f"aggregate diff review: {review}")
    else:
        outcomes["not_run"].append("aggregate diff review: no result supplied")

    passed = not (outcomes["failed"] or outcomes["not_run"] or blockers)
    summary = dict(
        state, status="in-progress" if passed else "failed", awaiting_confirmation=passed
    )
    text = report.render_report(
        workspace.name,
        summary,
        commits=commits,
        changed_files=changed_files,
        verification=outcomes,
        blockers=blockers,
        limitations=limitations,
        integration_actor=integration_actor,
        next_step=next_step,
    )
    text += f"\nRun: {uuid4()}\n"
    report.write_report(workspace, text)
    # Both outcomes have display evidence. Only a pass can authorize presentation.
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    state["integration_report_sha256"] = digest
    if passed:
        state["status"] = "in-progress"
        state["report_sha256"] = digest
    save_state(workspace, state)
    return "present-report" if passed else "failed"


def confirm_report(
    state: dict[str, Any], workspace: Path | None = None
) -> dict[str, Any]:
    return confirm_report_state(state, workspace)


def reject_report(state: dict[str, Any]) -> dict[str, Any]:
    return reject_report_state(state)


def clone_state(state: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(state)
