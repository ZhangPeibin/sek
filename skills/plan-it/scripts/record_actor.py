#!/usr/bin/env python3
"""Record the agent and model that wrote or checked a plan-it stage.

Usage:
    python3 scripts/record_actor.py <workspace> --stage requirement --written-by "build / model-a"
    python3 scripts/record_actor.py <workspace> --stage requirement --checked-by "verify / model-b"

Exit codes: 0 recorded, 1 findings, 2 unusable.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from check_state import parse_state
from planning_common import SENSITIVE_EVIDENCE, STAGES, read
from record_approval import render_state, write_state


def record(
    workspace: Path,
    stage: str,
    *,
    written_by: str | None = None,
    written_check: str | None = None,
    checked_by: str | None = None,
) -> list[str]:
    if written_by is None and checked_by is None:
        return ["provide --written-by and/or --checked-by"]
    if stage not in STAGES:
        return [f"unknown stage: {stage}"]
    if written_check is not None and written_by is None:
        return ["--written-check requires --written-by"]
    for value in (written_by, written_check, checked_by):
        if value is not None and (
            not value.strip() or len(value) > 2048 or not value.isprintable()
            or SENSITIVE_EVIDENCE.search(value)
        ):
            return ["invalid or sensitive stage actor or check"]
    state_path = workspace / "metadata" / "workflow.yaml"
    if not state_path.is_file():
        return [f"missing {state_path}"]
    state, problems = parse_state(read(state_path))
    if problems:
        return problems
    if state.get("workflow") != "plan-it@3":
        return ["workflow is not plan-it@3"]
    stage_state = state.get("stages", {}).get(stage)
    if stage_state is None:
        return [f"missing stage {stage}"]
    if written_by is not None:
        stage_state["written_by"] = written_by.strip()
        stage_state["written_check"] = (written_check or "").strip()
    if checked_by is not None:
        stage_state["checked_by"] = checked_by.strip()
    write_state(state_path, render_state(state))
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    parser.add_argument("--stage", required=True, choices=tuple(STAGES))
    parser.add_argument("--written-by", help="agent and model that wrote the stage artifacts")
    parser.add_argument("--written-check", help="actual check result from the writer")
    parser.add_argument("--checked-by", help="agent and model that verified or checked the stage")
    args = parser.parse_args()
    if not args.written_by and not args.checked_by:
        parser.error("provide --written-by and/or --checked-by")
    problems = record(
        args.workspace,
        args.stage,
        written_by=args.written_by,
        written_check=args.written_check,
        checked_by=args.checked_by,
    )
    if problems:
        print("; ".join(problems), file=sys.stderr)
        return 1
    print(f"recorded {args.stage} actors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
