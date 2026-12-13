#!/usr/bin/env python3
"""Check the planning state after the workspace is marked done.

    python3 scripts/check_state.py .sek/planning/<slug>

Reads `metadata/workflow.yaml` and fails when:

- the top-level status is not `done`
- a stage is not approved
- a stage names an approval id that has no entry
- one approval entry covers both the plan and review stages
- a recorded hash does not match the artifact on disk

The status must already be `done`. Fix the problems and rerun; revert to
`in-progress` only when you stop.

The YAML is parsed with a small reader for the shape this workflow writes;
there is no dependency on PyYAML. Exit code 0 when every check passes.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

STAGE_FIELDS = ("status", "approval_id", "approval_ids", "artifacts")


def inline_list(value: str) -> list[str]:
    inner = value.strip()[1:-1]
    return [item.strip().strip('"') for item in inner.split(",") if item.strip()]


def parse_state(text: str) -> dict:
    state: dict = {"mode": "", "status": "", "stages": {}, "approvals": []}
    section: str | None = None
    stage: dict | None = None
    approval: dict | None = None
    list_key: str | None = None

    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()

        if indent == 0:
            key, _, value = line.partition(":")
            if key in ("mode", "status"):
                state[key] = value.strip().strip('"')
            section = key if key in ("stages", "approvals") else None
            stage = approval = None
            list_key = None
            continue

        if section == "stages":
            if indent == 2 and line.endswith(":"):
                stage = {
                    "status": "",
                    "approval_id": "",
                    "approval_ids": [],
                    "artifacts": [],
                }
                state["stages"][line[:-1].strip()] = stage
                list_key = None
            elif indent == 4 and stage is not None:
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip().strip('"')
                if key == "approval_ids":
                    if value.startswith("["):
                        stage["approval_ids"] = inline_list(value)
                        list_key = None
                    else:
                        list_key = "approval_ids"
                elif key == "artifacts":
                    if value.startswith("["):
                        stage["artifacts"] = inline_list(value)
                        list_key = None
                    else:
                        list_key = "artifacts"
                elif key in ("status", "approval_id"):
                    stage[key] = value
            elif indent == 6 and line.startswith("- ") and stage is not None:
                item = line[2:].strip().strip('"')
                if list_key == "approval_ids":
                    stage["approval_ids"].append(item)
                elif list_key == "artifacts":
                    stage["artifacts"].append(item)

        elif section == "approvals":
            if line.startswith("- "):
                approval = {"id": "", "stage": "", "status": "", "artifacts": []}
                state["approvals"].append(approval)
                key, _, value = line[2:].partition(":")
                if key.strip() == "id":
                    approval["id"] = value.strip().strip('"')
                list_key = None
            elif indent == 4 and approval is not None:
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip().strip('"')
                if key in ("status", "stage", "invalidated_by"):
                    approval[key] = value
                elif key == "artifacts":
                    if value.startswith("["):
                        approval["artifacts"].extend(
                            {"artifact": name, "sha256": ""}
                            for name in inline_list(value)
                        )
                        list_key = None
                    else:
                        list_key = "artifacts"
            elif indent == 6 and line.startswith("- ") and approval is not None:
                key, _, value = line[2:].partition(":")
                if key.strip() == "artifact":
                    approval["artifacts"].append(
                        {"artifact": value.strip().strip('"'), "sha256": ""}
                    )
            elif (
                indent == 8
                and approval is not None
                and approval["artifacts"]
            ):
                key, _, value = line.partition(":")
                if key.strip() == "sha256":
                    approval["artifacts"][-1]["sha256"] = value.strip().strip('"')

    return state


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(workspace: Path) -> list[str]:
    state_path = workspace / "metadata" / "workflow.yaml"
    if not state_path.is_file():
        return [f"missing {state_path}"]
    state = parse_state(state_path.read_text(encoding="utf-8"))
    problems: list[str] = []

    if state.get("status") != "done":
        problems.append(f"status is {state.get('status')!r}, not 'done'")

    approvals = {entry["id"]: entry for entry in state.get("approvals", []) if entry.get("id")}
    if not approvals:
        problems.append("no approval entries")

    owners: dict[str, str] = {}
    for name, stage in state.get("stages", {}).items():
        if stage.get("status") != "approved":
            problems.append(f"stage {name} is {stage.get('status')!r}")
        ids = stage.get("approval_ids") or [stage.get("approval_id")]
        ids = [approval_id for approval_id in ids if approval_id]
        if not ids:
            problems.append(f"stage {name} has no approval id")
        for approval_id in ids:
            entry = approvals.get(approval_id)
            if entry is None:
                problems.append(f"stage {name} points at missing {approval_id}")
                continue
            if entry.get("status") != "approved":
                problems.append(f"{approval_id} is {entry.get('status')!r}")
            owner = owners.get(approval_id)
            if owner and owner != name:
                problems.append(
                    f"{approval_id} covers both {owner} and {name}"
                )
            else:
                owners[approval_id] = name

    for entry in approvals.values():
        for artifact in entry.get("artifacts", []):
            name = artifact.get("artifact")
            want = artifact.get("sha256")
            if not name or not want:
                continue
            path = workspace / name
            if not path.is_file():
                problems.append(f"{entry['id']}: missing {name}")
            elif digest(path) != want:
                problems.append(f"{entry['id']}: hash mismatch for {name}")

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    args = parser.parse_args()

    if not args.workspace.is_dir():
        print(f"not a directory: {args.workspace}", file=sys.stderr)
        return 2

    problems = check(args.workspace)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(
            f"\n{len(problems)} problem(s). Fix them, then run this check again; "
            "revert to in-progress only if you stop."
        )
        return 1

    print("ok: every stage is approved, every id resolves, every hash matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
