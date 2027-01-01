#!/usr/bin/env python3
"""Check the planning state after the workspace is marked done.

    python3 scripts/check_state.py .sek/planning/<slug>

A v3 workspace (``workflow: plan-it@3``) must have three approval
gates (Requirement, Tickets, Final Check), two verify-only stages (Code Plan
and Specs), exact artifact coverage from the approval entries, current hashes,
passing verification records whose input hashes match, and a report whose
Result is PASS.

A legacy two-stage workspace (``plan`` and ``review``) without a ``workflow``
key keeps the older checks: status, resolved approval ids, and recorded hashes.
Any other missing ``workflow`` key is an error.

The status must already be ``done``. Fix the problems and rerun; revert to
``in-progress`` only when you stop. Exit code 0 when every check passes.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from planning_common import (
    STAGES,
    check_report,
    check_stage,
    check_verifications,
    digest,
    read,
    specs,
    tickets,
    workspace_inventory,
)

STAGE_FIELDS = {
    "status",
    "approval_id",
    "approval_ids",
    "artifacts",
    "written_by",
    "written_check",
    "checked_by",
}
VERIFY_ONLY = {"code-plan", "specs"}
APPROVAL_FIELDS = {"id", "stage", "status", "artifacts", "approved_at", "said", "invalidated_by"}
TOP_FIELDS = {"workflow", "status", "stages", "approvals", "mode", "publish"}


def inline_list(value: str) -> list[str]:
    inner = value.strip()[1:-1]
    return [item.strip().strip('"').strip("'") for item in inner.split(",") if item.strip()]


def parse_state(text: str) -> tuple[dict, list[str]]:
    state: dict = {"workflow": "", "status": "", "stages": {}, "approvals": []}
    problems: list[str] = []
    seen_top: set[str] = set()
    section: str | None = None
    stage: dict | None = None
    stage_seen: set[str] = set()
    approval: dict | None = None
    approval_seen: set[str] = set()
    list_key: str | None = None

    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()

        if indent == 0:
            key, sep, value = line.partition(":")
            key = key.strip()
            if not sep:
                problems.append(f"line {lineno}: expected key: value")
                continue
            if key not in TOP_FIELDS:
                problems.append(f"line {lineno}: unknown top-level key {key!r}")
                continue
            if key in seen_top:
                problems.append(f"line {lineno}: duplicate top-level key {key!r}")
            seen_top.add(key)
            if key in ("workflow", "status", "mode", "publish"):
                state[key] = value.strip().strip('"').strip("'")
                section = None
            else:
                section = key
            stage = approval = None
            list_key = None
            continue

        if section == "stages":
            if indent == 2 and line.endswith(":"):
                name = line[:-1].strip()
                if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
                    problems.append(f"line {lineno}: invalid stage name {name!r}")
                if name in state["stages"]:
                    problems.append(f"line {lineno}: duplicate stage {name!r}")
                stage = {
                    "status": "",
                    "approval_id": "",
                    "approval_ids": [],
                    "artifacts": [],
                    "written_by": "",
                    "checked_by": "",
                    "_artifacts_written": False,
                }
                state["stages"][name] = stage
                stage_seen = set()
                list_key = None
                continue

            if stage is None:
                problems.append(f"line {lineno}: stage field outside a stage")
                continue
            if indent == 4:
                key, sep, value = line.partition(":")
                key = key.strip()
                if not sep:
                    problems.append(f"line {lineno}: expected key: value")
                    continue
                if key not in STAGE_FIELDS:
                    problems.append(f"line {lineno}: unknown stage key {key!r}")
                    continue
                if key in stage_seen:
                    problems.append(f"line {lineno}: duplicate stage key {key!r}")
                stage_seen.add(key)
                if key == "artifacts":
                    stage["_artifacts_written"] = True
                if key == "written_check" and value.strip().startswith('"'):
                    try:
                        stage[key] = json.loads(value.strip())
                    except json.JSONDecodeError:
                        problems.append(f"line {lineno}: invalid written_check")
                    list_key = None
                    continue
                value = value.strip().strip('"').strip("'")
                if key in ("status", "approval_id", "written_by", "written_check", "checked_by"):
                    stage[key] = value
                    list_key = None
                else:
                    if value.startswith("[") and value.endswith("]"):
                        stage[key] = inline_list(value)
                        list_key = None
                    elif value:
                        problems.append(f"line {lineno}: {key} must be a list")
                        list_key = None
                    else:
                        list_key = key
                continue

            if indent == 6 and line.startswith("- ") and list_key:
                item = line[2:].strip().strip('"').strip("'")
                stage[list_key].append(item)
                continue

            problems.append(f"line {lineno}: unexpected stage line {line!r}")
            continue

        if section == "approvals":
            if indent == 2 and line.startswith("- "):
                approval = {"id": "", "stage": "", "status": "", "artifacts": []}
                state["approvals"].append(approval)
                approval_seen = set()
                list_key = None
                key, sep, value = line[2:].partition(":")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key != "id" or not sep:
                    problems.append(f"line {lineno}: an approval must start with '- id: A-NNN'")
                    continue
                approval["id"] = value
                approval_seen.add("id")
                continue

            if approval is None:
                problems.append(f"line {lineno}: approval field outside an approval")
                continue
            if indent == 4:
                key, sep, value = line.partition(":")
                key = key.strip()
                if not sep:
                    problems.append(f"line {lineno}: expected key: value")
                    continue
                if key not in APPROVAL_FIELDS:
                    problems.append(f"line {lineno}: unknown approval key {key!r}")
                    continue
                if key in approval_seen:
                    problems.append(f"line {lineno}: duplicate approval key {key!r}")
                approval_seen.add(key)
                value = value.strip().strip('"').strip("'")
                if key in ("stage", "status", "approved_at", "said", "invalidated_by"):
                    approval[key] = value
                    list_key = None
                elif key == "artifacts":
                    if value.startswith("[") and value.endswith("]"):
                        for name in inline_list(value):
                            approval["artifacts"].append({"artifact": name, "sha256": ""})
                        list_key = None
                    elif value:
                        problems.append(f"line {lineno}: artifacts must be a list")
                        list_key = None
                    else:
                        list_key = "artifacts"
                continue

            if indent == 6 and line.startswith("- ") and list_key == "artifacts":
                key, sep, value = line[2:].partition(":")
                key = key.strip()
                if key != "artifact" or not sep:
                    problems.append(f"line {lineno}: expected '- artifact: path'")
                    continue
                approval["artifacts"].append(
                    {"artifact": value.strip().strip('"').strip("'"), "sha256": ""}
                )
                continue

            if indent == 8 and list_key == "artifacts" and approval["artifacts"]:
                key, sep, value = line.partition(":")
                key = key.strip()
                if key != "sha256" or not sep:
                    problems.append(f"line {lineno}: expected 'sha256: hash'")
                    continue
                approval["artifacts"][-1]["sha256"] = value.strip().strip('"').strip("'")
                continue

            problems.append(f"line {lineno}: unexpected approval line {line!r}")
            continue

        problems.append(f"line {lineno}: line outside a section")

    return state, problems


def _resolve_stage_ids(stage: dict, name: str, problems: list[str]) -> list[str]:
    single = stage.get("approval_id") or ""
    many = stage.get("approval_ids") or []
    if single and many:
        problems.append(f"stage {name} uses both approval_id and approval_ids")
    ids = [single] if single else list(many)
    ids = [str(item) for item in ids if item]
    if not ids:
        problems.append(f"stage {name} has no approval id")
    if len(ids) != len(set(ids)):
        problems.append(f"stage {name} repeats an approval id")
    return ids


def _artifact_set(names: list[str], label: str, problems: list[str]) -> set[str]:
    result: set[str] = set()
    for name in names:
        normalized = name.strip().replace("\\", "/")
        if not normalized or normalized.startswith("/") or ".." in normalized.split("/"):
            problems.append(f"{label}: invalid artifact path {name!r}")
            continue
        if normalized in result:
            problems.append(f"{label}: duplicate artifact {normalized}")
            continue
        result.add(normalized)
    return result


def _check_legacy(state: dict, workspace: Path) -> list[str]:
    problems: list[str] = []
    if state.get("status") != "done":
        problems.append(f"status is {state.get('status')!r}, not 'done'")
    approvals = {
        entry.get("id"): entry
        for entry in state.get("approvals", [])
        if entry.get("id")
    }
    if not approvals:
        problems.append("no approval entries")
    owners: dict[str, str] = {}
    for name, stage in state.get("stages", {}).items():
        if stage.get("status") != "approved":
            problems.append(f"stage {name} is {stage.get('status')!r}")
        for approval_id in _resolve_stage_ids(stage, name, problems):
            entry = approvals.get(approval_id)
            if entry is None:
                problems.append(f"stage {name} points at missing {approval_id}")
                continue
            if entry.get("status") != "approved":
                problems.append(f"{approval_id} is {entry.get('status')!r}")
            owner = owners.get(approval_id)
            if owner and owner != name:
                problems.append(f"{approval_id} covers both {owner} and {name}")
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


def _expected_approval_artifacts(workspace: Path) -> dict[str, set[str]]:
    spec_paths = {path.relative_to(workspace).as_posix() for path in specs(workspace)}
    ticket_paths = {path.relative_to(workspace).as_posix() for path in tickets(workspace)}
    return {
        "requirement": {"requirement-brief.md"},
        "tickets": {"code-plan.md"} | spec_paths | ticket_paths,
        "final-check": {"reports/consistency-report.md"},
    }


def _check_v3(state: dict, workspace: Path) -> list[str]:
    problems: list[str] = []
    if state.get("status") != "done":
        problems.append(f"status is {state.get('status')!r}, not 'done'")

    stages = state.get("stages", {})
    if set(stages) != set(STAGES):
        missing = ", ".join(sorted(set(STAGES) - set(stages))) or "none"
        extra = ", ".join(sorted(set(stages) - set(STAGES))) or "none"
        problems.append(f"stages must be {list(STAGES)}; missing: {missing}; extra: {extra}")

    inventory = workspace_inventory(workspace)
    for name in sorted(inventory):
        if not (workspace / name).is_file():
            problems.append(f"missing plan artifact {name}")

    approvals: dict[str, dict] = {}
    for entry in state.get("approvals", []):
        approval_id = entry.get("id") or ""
        if not approval_id:
            problems.append("approval entry has no id")
            continue
        if approval_id in approvals:
            problems.append(f"duplicate approval id {approval_id}")
            continue
        approvals[approval_id] = entry

    expected = _expected_approval_artifacts(workspace)
    referenced: set[str] = set()
    covered: dict[str, str] = {}

    for name in STAGES:
        stage = stages.get(name)
        if stage is None:
            continue
        if stage.get("_artifacts_written"):
            problems.append(
                f"stage {name} has an artifacts list; remove it, the inventory is derived"
            )

        if name in VERIFY_ONLY:
            if stage.get("status") != "verified":
                problems.append(f"stage {name} is {stage.get('status')!r}, expected 'verified'")
            if stage.get("approval_id") or stage.get("approval_ids"):
                problems.append(f"stage {name} is verify-only and must not have an approval id")
            continue

        if stage.get("status") != "approved":
            problems.append(f"stage {name} is {stage.get('status')!r}, expected 'approved'")
        ids = _resolve_stage_ids(stage, name, problems)
        if len(ids) != 1:
            problems.append(f"stage {name} must use one approval entry")

        entry_artifacts: set[str] = set()
        for approval_id in ids:
            referenced.add(approval_id)
            entry = approvals.get(approval_id)
            if entry is None:
                problems.append(f"stage {name} points at missing {approval_id}")
                continue
            if entry.get("status") != "approved":
                problems.append(f"{approval_id} is {entry.get('status')!r}")
            if entry.get("stage") != name:
                problems.append(f"{approval_id} names stage {entry.get('stage')!r}, expected {name}")
            if not entry.get("approved_at"):
                problems.append(f"{approval_id}: approved_at is missing")
            if not entry.get("said"):
                problems.append(f"{approval_id}: said is missing")
            entry_set = _artifact_set(
                [item.get("artifact", "") for item in entry.get("artifacts", [])],
                f"{approval_id}",
                problems,
            )
            entry_artifacts |= entry_set
            for item in entry.get("artifacts", []):
                artifact = item.get("artifact", "")
                normalized = artifact.strip().replace("\\", "/")
                want_hash = item.get("sha256", "")
                if (
                    not normalized
                    or normalized.startswith("/")
                    or ".." in normalized.split("/")
                ):
                    continue
                if not want_hash:
                    problems.append(f"{approval_id}: {normalized} has no sha256")
                    continue
                if not re.fullmatch(r"[0-9a-fA-F]{64}", want_hash):
                    problems.append(f"{approval_id}: {normalized} has an invalid sha256")
                    continue
                path = workspace / normalized
                if not path.is_file():
                    problems.append(f"{approval_id}: missing {normalized}")
                elif digest(path) != want_hash.lower():
                    problems.append(f"{approval_id}: hash mismatch for {normalized}")

        want = expected.get(name, set())
        if entry_artifacts != want:
            for artifact in sorted(want - entry_artifacts):
                problems.append(f"stage {name}: approval does not cover {artifact}")
            for artifact in sorted(entry_artifacts - want):
                problems.append(f"stage {name}: approval covers extra {artifact}")

        for artifact in sorted(entry_artifacts):
            owner = covered.get(artifact)
            if owner:
                problems.append(f"{artifact} is claimed by both {owner} and {name}")
            else:
                covered[artifact] = name

    if covered != set(inventory):
        for artifact in sorted(set(inventory) - set(covered)):
            problems.append(f"{artifact} is not covered by an approval gate")
        for artifact in sorted(set(covered) - set(inventory)):
            problems.append(f"{artifact} is covered but is not a plan artifact")

    for approval_id, entry in sorted(approvals.items()):
        if approval_id in referenced:
            continue
        if entry.get("status") == "approved":
            problems.append(f"{approval_id} is approved but no gate uses it; invalidate it")

    problems.extend(check_stage(workspace, "all"))
    problems.extend(check_verifications(workspace))
    problems.extend(check_report(workspace))
    return problems


def check(workspace: Path) -> list[str]:
    state_path = workspace / "metadata" / "workflow.yaml"
    if not state_path.is_file():
        return [f"missing {state_path}"]
    state, problems = parse_state(read(state_path))
    workflow = state.get("workflow", "")
    if workflow == "plan-it@3":
        problems.extend(_check_v3(state, workspace))
    elif not workflow and set(state.get("stages", {})) == {"plan", "review"}:
        problems.extend(_check_legacy(state, workspace))
    elif not workflow:
        problems.append(
            "workflow key is missing; a new workspace must say plan-it@3"
        )
    else:
        problems.append(f"unsupported workflow {workflow!r}")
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

    print("ok: every required stage, artifact, and verification check passes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
