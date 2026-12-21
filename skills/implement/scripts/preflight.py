#!/usr/bin/env python3
"""Validate an approved task-definition workspace before implementation.

    python3 scripts/preflight.py <workspace> [--ticket T001]

Prints a JSON report. Exit code 0 when implementation may proceed, 1 when it
must stop, 2 for argument or missing-script errors.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import implementation_state  # noqa: E402


def _task_definition_scripts() -> Path | None:
    override = os.environ.get("SEK_TASK_DEFINITION_SCRIPTS")
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    candidates.extend(
        [
            Path(__file__).resolve().parents[2] / "task-definition" / "scripts",
            Path.home() / ".agents" / "skills" / "task-definition" / "scripts",
            Path.home() / ".sek" / "cache" / "skills" / "task-definition" / "scripts",
        ]
    )
    for candidate in candidates:
        if (candidate / "check_state.py").is_file():
            return candidate
    return None


def _load_planning_modules(script_dir: Path):
    path = str(script_dir)
    if path not in sys.path:
        sys.path.insert(0, path)
    import check_state  # type: ignore  # noqa: PLC0415
    import planning_common  # type: ignore  # noqa: PLC0415

    return check_state, planning_common


def ticket_records(workspace: Path, planning_common) -> list[dict]:
    entries: list[dict] = []
    for path in planning_common.tickets(workspace):
        ticket_id = planning_common.ticket_id(path)
        if not ticket_id:
            continue
        text = planning_common.read(path)
        entries.append(
            {
                "id": ticket_id,
                "blocked_by": sorted(planning_common.ticket_blocked_by(text)),
                "spec": planning_common.ticket_spec(text) or "",
            }
        )
    return sorted(entries, key=lambda item: item["id"])


def unresolved_open_questions(workspace: Path, planning_common) -> list[str]:
    problems: list[str] = []
    for spec_path in planning_common.specs(workspace):
        text = planning_common.read(spec_path)
        for bullet in planning_common.bullets(
            planning_common.section(text, "Open Questions")
        ):
            value = bullet.lstrip("-* ").strip()
            if value.lower() in ("none", "none.", "n/a"):
                continue
            problems.append(
                f"{spec_path.relative_to(workspace).as_posix()}: unresolved open question: {value}"
            )
    return problems


def preflight(workspace: Path, ticket_id: str | None = None) -> dict:
    workspace = Path(workspace)
    report: dict = {
        "ok": False,
        "workspace": str(workspace),
        "ticket": ticket_id,
        "problems": [],
        "tickets": [],
        "ready": [],
        "verified": [],
        "already_verified": False,
    }
    if not workspace.is_dir():
        report["problems"].append(f"workspace is not a directory: {workspace}")
        return report
    scripts = _task_definition_scripts()
    if scripts is None:
        report["problems"].append(
            "task-definition scripts are not installed; cannot verify planning state"
        )
        return report
    check_state, planning_common = _load_planning_modules(scripts)
    problems = list(check_state.check(workspace))
    problems.extend(unresolved_open_questions(workspace, planning_common))
    report["problems"] = problems
    tickets = ticket_records(workspace, planning_common)
    report["tickets"] = tickets

    state, state_problems = implementation_state.load_state(workspace)
    if state_problems:
        report["problems"].extend(state_problems)
        return report
    phases = {
        item["id"]: (
            state["tickets"].get(item["id"], {}).get("status", "pending")
            if state is not None
            else "pending"
        )
        for item in tickets
    }
    verified = sorted(ticket_id for ticket_id, phase in phases.items() if phase == "verified")
    report["verified"] = verified
    effective = {
        ticket_id: ("verified" if phase == "verified" else "pending")
        for ticket_id, phase in phases.items()
    }
    if ticket_id is not None:
        if ticket_id not in phases:
            report["problems"].append(f"unknown ticket: {ticket_id}")
            return report
        if effective[ticket_id] == "verified":
            report["already_verified"] = True
            report["ok"] = not report["problems"]
            return report
        entry = next(item for item in tickets if item["id"] == ticket_id)
        unfinished = [
            blocker
            for blocker in entry["blocked_by"]
            if effective.get(blocker) != "verified"
        ]
        if unfinished:
            report["problems"].append(
                f"ticket {ticket_id} is blocked by unfinished ticket(s): "
                + ", ".join(unfinished)
            )
            return report
        report["ready"] = [ticket_id]
        report["ok"] = not report["problems"]
        return report

    ready = implementation_state_workspace_ready(tickets, effective)
    report["ready"] = ready
    if tickets and not ready and len(verified) != len(tickets):
        report["problems"].append(
            "no ready tickets: remaining tickets are blocked or depend on unfinished work"
        )
    report["ok"] = not report["problems"]
    return report


def implementation_state_workspace_ready(
    tickets: list[dict], phases: dict[str, str]
) -> list[str]:
    ready: list[str] = []
    for entry in sorted(tickets, key=lambda item: item["id"]):
        ticket_id = entry["id"]
        if phases.get(ticket_id) == "verified":
            continue
        if all(phases.get(blocker) == "verified" for blocker in entry["blocked_by"]):
            ready.append(ticket_id)
    return ready


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--ticket")
    args = parser.parse_args(argv)
    report = preflight(args.workspace, args.ticket)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
