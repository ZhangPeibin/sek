#!/usr/bin/env python3
"""Record or invalidate a plan-it approval entry.

Usage:
    python3 scripts/record_approval.py <workspace> --stage requirement|tickets|final-check --id A001 --said "The requirement is right."
    python3 scripts/record_approval.py <workspace> --invalidate A001 --reason "The Spec changed."

The script refuses to record an approval until the gate's verification records
pass. It writes the artifact hashes, removes any old stage ``artifacts`` list,
and updates the stage summary. Exit codes: 0 pass, 1 findings, 2 unusable.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from check_state import parse_state
from planning_common import (
    STAGES,
    check_report,
    check_verifications,
    digest,
    read,
    specs,
    tickets,
)

GATES = {
    "requirement": "Requirement",
    "tickets": "Plan",
    "final-check": "Report",
}
VERIFY_ONLY = {"code-plan", "specs"}


def expected_artifacts(workspace: Path, stage: str) -> list[str]:
    if stage == "requirement":
        return ["requirement-brief.md"]
    if stage == "tickets":
        return [
            "code-plan.md",
            *[path.relative_to(workspace).as_posix() for path in specs(workspace)],
            *[path.relative_to(workspace).as_posix() for path in tickets(workspace)],
        ]
    if stage == "final-check":
        return ["reports/consistency-report.md"]
    return []


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def render_state(state: dict) -> str:
    lines: list[str] = []
    workflow = state.get("workflow", "")
    status = state.get("status", "")
    if workflow:
        lines.append(f"workflow: {workflow}")
    lines.append(f"status: {status}")
    if state.get("publish"):
        lines.append(f"publish: {state['publish']}")
    if state.get("mode"):
        lines.append(f"mode: {state['mode']}")
    lines.append("stages:")
    for name in STAGES:
        stage = state.get("stages", {}).get(name)
        if stage is None:
            continue
        lines.append(f"  {name}:")
        lines.append(f"    status: {stage.get('status', 'pending')}")
        if stage.get("written_by"):
            lines.append(f"    written_by: {_quote(str(stage['written_by']))}")
        if stage.get("written_check"):
            lines.append(f"    written_check: {_quote(str(stage['written_check']))}")
        if stage.get("checked_by"):
            lines.append(f"    checked_by: {_quote(str(stage['checked_by']))}")
        if stage.get("approval_id"):
            lines.append(f"    approval_id: {stage['approval_id']}")
        if stage.get("approval_ids"):
            lines.append("    approval_ids:")
            for approval_id in stage["approval_ids"]:
                lines.append(f"      - {approval_id}")
    lines.append("approvals:")
    for entry in state.get("approvals", []):
        lines.append(f"  - id: {entry.get('id', '')}")
        lines.append(f"    stage: {entry.get('stage', '')}")
        lines.append(f"    status: {entry.get('status', '')}")
        artifacts = entry.get("artifacts", [])
        if artifacts:
            lines.append("    artifacts:")
            for artifact in artifacts:
                lines.append(f"      - artifact: {_quote(str(artifact.get('artifact', '')))}")
                lines.append(f"        sha256: {artifact.get('sha256', '')}")
        if entry.get("approved_at"):
            lines.append(f"    approved_at: {entry['approved_at']}")
        if entry.get("said"):
            lines.append(f"    said: {_quote(str(entry['said']))}")
        if entry.get("invalidated_by"):
            lines.append(f"    invalidated_by: {_quote(str(entry['invalidated_by']))}")
    return "\n".join(lines) + "\n"


def write_state(path: Path, text: str) -> None:
    handle, tmp = tempfile.mkstemp(dir=path.parent, prefix=".workflow.", suffix=".yaml")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _load(workspace: Path) -> tuple[dict | None, list[str]]:
    state_path = workspace / "metadata" / "workflow.yaml"
    if not state_path.is_file():
        return None, [f"missing {state_path}"]
    state, problems = parse_state(read(state_path))
    if problems:
        return None, problems
    if state.get("workflow") != "plan-it@3":
        return None, ["workflow is not plan-it@3"]
    if state.get("status") == "done":
        return None, ["workspace is done; reopen it with a Change Proposal first"]
    if set(state.get("stages", {})) != set(STAGES):
        return None, [f"stages must be {list(STAGES)}"]
    return state, []


def _verification_problems(workspace: Path, stage: str) -> list[str]:
    problems: list[str] = []
    if stage == "requirement":
        problems.extend(check_verifications(workspace, stage="requirement"))
    elif stage == "tickets":
        for upstream in ("code-plan", "specs", "tickets"):
            problems.extend(check_verifications(workspace, stage=upstream))
    elif stage == "final-check":
        problems.extend(check_verifications(workspace))
        problems.extend(check_report(workspace))
    return problems


def record(
    workspace: Path,
    stage: str,
    approval_id: str,
    said: str,
    approved_at: str | None = None,
) -> list[str]:
    if stage not in GATES:
        return [f"unknown approval gate {stage!r}"]
    if not re.fullmatch(r"A\d{3}", approval_id):
        return [f"invalid approval id {approval_id!r}"]
    state, problems = _load(workspace)
    if state is None:
        return problems

    if stage in ("tickets", "final-check"):
        if state["stages"]["requirement"].get("status") != "approved":
            return ["the Requirement gate is not approved"]
    if stage == "final-check":
        if state["stages"]["tickets"].get("status") != "approved":
            return ["the Plan gate is not approved"]
    for name in VERIFY_ONLY:
        if state["stages"][name].get("approval_id") or state["stages"][name].get("approval_ids"):
            return [f"stage {name} is verify-only and must not have an approval id"]

    summary = state["stages"][stage]
    if summary.get("approval_id") or summary.get("approval_ids"):
        return [f"stage {stage} already has an approval; invalidate it first"]
    if any(item.get("id") == approval_id for item in state.get("approvals", [])):
        return [f"approval id {approval_id} already exists"]

    problems = _verification_problems(workspace, stage)
    if problems:
        return problems

    artifacts = expected_artifacts(workspace, stage)
    if not artifacts:
        return [f"stage {stage} has no artifacts"]
    entries: list[dict] = []
    for name in artifacts:
        path = workspace / name
        if not path.is_file():
            problems.append(f"missing {name}")
            continue
        entries.append({"artifact": name, "sha256": digest(path)})
    if problems:
        return problems

    timestamp = approved_at or datetime.now().astimezone().isoformat(timespec="seconds")
    if stage in ("tickets", "final-check"):
        for name in ("code-plan", "specs"):
            verify_stage = state["stages"][name]
            verify_stage["status"] = "verified"
            verify_stage["approval_id"] = ""
            verify_stage["approval_ids"] = []
            verify_stage["artifacts"] = []
            verify_stage["_artifacts_written"] = False
    summary["status"] = "approved"
    summary["approval_id"] = approval_id
    summary["approval_ids"] = []
    summary["artifacts"] = []
    summary["_artifacts_written"] = False
    state["approvals"].append(
        {
            "id": approval_id,
            "stage": stage,
            "status": "approved",
            "artifacts": entries,
            "approved_at": timestamp,
            "said": said,
        }
    )
    state_path = workspace / "metadata" / "workflow.yaml"
    write_state(state_path, render_state(state))
    return []


def invalidate(workspace: Path, approval_id: str, reason: str) -> list[str]:
    state, problems = _load(workspace)
    if state is None:
        return problems
    entry = next(
        (item for item in state.get("approvals", []) if item.get("id") == approval_id),
        None,
    )
    if entry is None:
        return [f"unknown approval id {approval_id!r}"]
    entry["status"] = "invalidated"
    entry["invalidated_by"] = reason
    for name, stage in state.get("stages", {}).items():
        if stage.get("approval_id") == approval_id:
            stage["approval_id"] = ""
            stage["approval_ids"] = []
            stage["status"] = "pending"
        elif approval_id in stage.get("approval_ids", []):
            stage["approval_ids"] = [
                item for item in stage["approval_ids"] if item != approval_id
            ]
            if not stage["approval_ids"]:
                stage["status"] = "pending"
    write_state(workspace / "metadata" / "workflow.yaml", render_state(state))
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    parser.add_argument("--stage", choices=tuple(GATES), help="the approval gate to record")
    parser.add_argument("--id", help="the approval id, for example A001")
    parser.add_argument("--said", help="the user's exact words")
    parser.add_argument("--approved-at", help="ISO timestamp; defaults to now")
    parser.add_argument("--invalidate", metavar="A-NNN", help="invalidate an existing approval")
    parser.add_argument("--reason", help="why the approval is invalidated")
    args = parser.parse_args()

    if not args.workspace.is_dir():
        print(f"not a directory: {args.workspace}", file=sys.stderr)
        return 2

    if args.invalidate:
        if not args.reason:
            print("--invalidate needs --reason", file=sys.stderr)
            return 2
        problems = invalidate(args.workspace, args.invalidate, args.reason)
        if problems:
            print("\n".join(f"FAIL {problem}" for problem in problems))
            return 1
        print(f"invalidated {args.invalidate}")
        return 0

    if not args.stage or not args.id or not args.said:
        print("recording needs --stage, --id, and --said", file=sys.stderr)
        return 2
    problems = record(
        args.workspace,
        args.stage,
        args.id,
        args.said,
        args.approved_at,
    )
    if problems:
        print("\n".join(f"FAIL {problem}" for problem in problems))
        return 1
    print(f"recorded {args.id} at {args.stage}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
