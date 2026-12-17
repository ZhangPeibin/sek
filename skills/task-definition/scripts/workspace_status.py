#!/usr/bin/env python3
"""Print the status of every task-definition workspace under a planning directory.

    python3 scripts/workspace_status.py <planning-dir> [--json]

The output is a read-only schema 1 view: no file is written and no command is
run. With --json it prints one document with the workspaces sorted by slug.
Stages are reported with the state recorded in ``metadata/workflow.yaml`` and
the state computed from the current artifacts, verification records, and
approval entries:

- ``pending``: recorded pending and no artifact or verification record exists.
- ``in-progress``: recorded pending, work has started, and no stale or failed
  verification was found.
- ``awaiting-approval``: an approval gate is recorded pending and every check,
  verification record, and verdict passes.
- ``verified``: a verify-only stage passes its checks and verification.
- ``approved``: an approval gate is recorded approved and its approval entry
  still matches the artifacts.
- ``needs-attention``: verification failed, evidence went stale, or a recorded
  verified/approved stage no longer passes.

Exit codes: 0 output produced, 2 the planning directory is unusable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from check_state import check as check_state_workspace, parse_state
from planning_common import (
    STAGES,
    check_all,
    check_brief,
    check_plan,
    check_report,
    check_specs,
    check_tickets,
    check_verifications,
    digest,
    parse_verification,
    read,
)

SCHEMA = 1
WORKFLOW = "task-definition@3"
GATES = {
    "requirement": "Requirement",
    "tickets": "Plan",
    "final-check": "Report",
}
STAGE_CHECKS = {
    "requirement": check_brief,
    "code-plan": check_plan,
    "specs": check_specs,
    "tickets": check_tickets,
    "final-check": check_all,
}
ARTIFACT_GLOBS = {
    "requirement": ("requirement-brief.md",),
    "code-plan": ("code-plan.md",),
    "specs": ("specs/*.md",),
    "tickets": ("tickets/*.md",),
    "final-check": ("reports/consistency-report.md",),
}
VERIFICATION_GLOBS = {
    "requirement": ("metadata/verification/requirement.md",),
    "code-plan": ("metadata/verification/code-plan.md",),
    "specs": ("metadata/verification/specs/*.md",),
    "tickets": ("metadata/verification/tickets/*.md",),
    "final-check": (),
}
REPORT_PATH = "reports/consistency-report.md"


def _matches(workspace: Path, patterns: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    for pattern in patterns:
        path = workspace / pattern
        if "*" in pattern:
            found.extend(item for item in sorted(workspace.glob(pattern)) if item.is_file())
        elif path.is_file():
            found.append(path)
    return found


def _relative(workspace: Path, paths: list[Path]) -> list[str]:
    return [path.relative_to(workspace).as_posix() for path in paths]


def _updated_at(workspace: Path) -> str:
    stamps = [path.stat().st_mtime for path in workspace.rglob("*") if path.is_file()]
    if not stamps:
        return ""
    return (
        datetime.fromtimestamp(max(stamps), timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _requirement(brief: str) -> str:
    match = re.search(r"\bREQ-\d+\b", brief)
    return match.group(0) if match else ""


def _title(brief: str) -> str:
    for line in brief.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def _verification(workspace: Path, stage: str) -> dict:
    if stage == "final-check":
        return {"records": [], "problems": check_report(workspace)}
    records = []
    for path in _matches(workspace, VERIFICATION_GLOBS[stage]):
        parsed = parse_verification(path)
        records.append(
            {
                "path": path.relative_to(workspace).as_posix(),
                "verdict": parsed["verdict"],
            }
        )
    return {
        "records": records,
        "problems": check_verifications(workspace, stage=stage),
    }


def _approval(workspace: Path, state: dict, stage: str, raw_stage: dict) -> tuple[dict | None, list[str]]:
    ids: list[str] = []
    single = str(raw_stage.get("approval_id", "") or "")
    if single:
        ids.append(single)
    ids.extend(str(item) for item in raw_stage.get("approval_ids", []) or [] if item)
    if not ids:
        return None, []

    entries = {
        entry.get("id"): entry
        for entry in state.get("approvals", [])
        if isinstance(entry, dict) and entry.get("id")
    }
    problems: list[str] = []
    approved_at = ""
    for approval_id in ids:
        entry = entries.get(approval_id)
        if entry is None:
            problems.append(f"approval {approval_id} is missing")
            continue
        if entry.get("status") != "approved":
            problems.append(
                f"approval {approval_id} is {entry.get('status') or 'unknown'}"
            )
        if entry.get("stage") != stage:
            problems.append(
                f"approval {approval_id} names stage "
                f"{entry.get('stage') or 'none'}, expected {stage}"
            )
        if entry.get("approved_at"):
            approved_at = str(entry["approved_at"])
        for item in entry.get("artifacts", []) or []:
            if not isinstance(item, dict):
                continue
            name = item.get("artifact", "") or ""
            want = str(item.get("sha256", "") or "")
            if not name:
                continue
            path = workspace / name
            if not path.is_file():
                problems.append(f"approval {approval_id}: missing {name}")
            elif want and digest(path) != want.lower():
                problems.append(f"approval {approval_id}: hash mismatch for {name}")

    return {"ids": ids, "approved_at": approved_at, "problems": problems}, problems


def _stage_status(workspace: Path, state: dict, stage: str) -> dict:
    raw_stage = (state.get("stages", {}) or {}).get(stage) or {}
    recorded = str(raw_stage.get("status", "") or "pending")
    checks = STAGE_CHECKS[stage](workspace)
    verification = _verification(workspace, stage)
    approval, approval_problems = _approval(workspace, state, stage, raw_stage)
    artifacts = _relative(workspace, _matches(workspace, ARTIFACT_GLOBS[stage]))

    verification_failed = any(
        record["verdict"] != "pass" for record in verification["records"]
    )
    if (
        stage == "final-check"
        and (workspace / REPORT_PATH).is_file()
        and verification["problems"]
    ):
        verification_failed = True
    stale = any(
        "hash mismatch" in problem
        for problem in verification["problems"] + approval_problems
    )
    problems = checks + verification["problems"] + approval_problems
    gate = "approval" if stage in GATES else "verify"
    started = bool(artifacts) or bool(verification["records"])

    if recorded == "approved":
        computed = "approved" if not problems and not verification_failed else "needs-attention"
    elif recorded == "verified":
        computed = "verified" if not problems and not verification_failed else "needs-attention"
    elif recorded == "pending":
        if verification_failed:
            computed = "needs-attention"
        elif not problems:
            computed = "awaiting-approval" if gate == "approval" else "verified"
        elif stale:
            computed = "needs-attention"
        else:
            computed = "in-progress" if started else "pending"
    else:
        computed = "needs-attention"

    return {
        "id": stage,
        "gate": gate,
        "approval_name": GATES.get(stage, ""),
        "recorded": recorded,
        "status": computed,
        "approval": approval,
        "artifacts": artifacts,
        "checks": checks,
        "verification": verification,
        "verification_failed": verification_failed,
        "stale": stale,
    }


def _published(workspace: Path) -> dict | None:
    path = workspace / "metadata" / "github.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "repo": "",
            "issues": [],
            "problems": [f"metadata/github.json: {exc}"],
        }
    if not isinstance(data, dict) or not isinstance(data.get("issues", {}), dict):
        return {
            "repo": "",
            "issues": [],
            "problems": ["metadata/github.json: expected an object with issues"],
        }
    issues = []
    for key, item in sorted(data.get("issues", {}).items()):
        if ":" not in key or not isinstance(item, dict):
            continue
        number = item.get("number")
        if not isinstance(number, int):
            continue
        kind, artifact_id = key.split(":", 1)
        if kind not in ("spec", "ticket") or not artifact_id:
            continue
        issues.append({"kind": kind, "id": artifact_id, "number": number})
    return {
        "repo": str(data.get("repo", "") or ""),
        "issues": issues,
        "problems": [],
    }


def _stage_message(stage: dict) -> str:
    if stage["verification_failed"]:
        for record in stage["verification"]["records"]:
            if record["verdict"] != "pass":
                return f"{record['path']}: verdict is {record['verdict'] or 'missing'}"
        if stage["verification"]["problems"]:
            return stage["verification"]["problems"][0]
    for problem in (
        stage["checks"]
        + stage["verification"]["problems"]
        + ((stage["approval"] or {}).get("problems") or [])
    ):
        return problem
    return "stage needs attention"


def _attention(
    overall: str,
    stages: list[dict],
    state_checks: list[str],
    problems: list[str],
    current: str,
) -> dict | None:
    if overall in ("invalid", "invalid-done"):
        first = state_checks[0] if state_checks else problems[0]
        return {"kind": "invalid", "stage": None, "message": first}
    for stage in stages:
        if stage["status"] != "needs-attention":
            continue
        if stage["verification_failed"] or stage["stale"]:
            if stage["verification_failed"]:
                kind = "verification"
            else:
                kind = "stale"
        else:
            kind = "stale"
        return {
            "kind": kind,
            "stage": stage["id"],
            "message": _stage_message(stage),
        }
    for stage in stages:
        if stage["id"] == current and stage["status"] == "awaiting-approval":
            return {
                "kind": "approval",
                "stage": stage["id"],
                "approval_name": stage["approval_name"],
                "message": f"{stage['approval_name']} is ready for approval",
            }
    return None


def workspace_status(workspace: Path) -> dict:
    state_path = workspace / "metadata" / "workflow.yaml"
    problems: list[str] = []
    state: dict = {}
    if not state_path.is_file():
        problems.append("missing metadata/workflow.yaml")
    else:
        state, parse_problems = parse_state(read(state_path))
        problems.extend(parse_problems)

    workflow = str(state.get("workflow", "") or "")
    raw_status = str(state.get("status", "") or "in-progress")
    if state_path.is_file():
        if workflow != WORKFLOW:
            problems.append(f"unsupported workflow {workflow!r}; expected {WORKFLOW!r}")
        if raw_status not in ("in-progress", "done"):
            problems.append(
                f"workflow status is {raw_status!r}; expected 'in-progress' or 'done'"
            )
    structured = not problems

    stages = [_stage_status(workspace, state, stage) for stage in STAGES]
    state_checks: list[str] = []
    if structured and raw_status == "done":
        state_checks = check_state_workspace(workspace)
        problems.extend(state_checks)

    if not structured:
        overall = "invalid"
    elif raw_status == "done":
        overall = "done" if not state_checks else "invalid-done"
    else:
        overall = "in-progress"

    current = next(
        (stage["id"] for stage in stages if stage["status"] not in ("approved", "verified")),
        "done",
    )
    brief = read(workspace / "requirement-brief.md")
    return {
        "slug": workspace.name,
        "title": _title(brief),
        "requirement": _requirement(brief),
        "workflow": workflow,
        "publish": str(state.get("publish", "") or ""),
        "status": overall,
        "current_stage": current,
        "attention": _attention(overall, stages, state_checks, problems, current),
        "problems": problems,
        "stages": stages,
        "published": _published(workspace),
        "updated_at": _updated_at(workspace),
    }


def collect(planning_dir: Path) -> dict:
    workspaces = [
        workspace_status(path)
        for path in sorted(planning_dir.iterdir(), key=lambda item: item.name)
        if path.is_dir()
    ]
    return {"schema": SCHEMA, "workspaces": workspaces}


def render_text(data: dict) -> str:
    if not data["workspaces"]:
        return "No planning workspaces."
    lines: list[str] = []
    for item in data["workspaces"]:
        req = f" {item['requirement']}" if item["requirement"] else ""
        title = f"  {item['title']}" if item["title"] else ""
        lines.append(f"{item['slug']}: {item['status']}{req}{title}")
        lines.append(f"  stage: {item['current_stage']}")
        attention = item["attention"]
        if attention:
            where = f" at {attention['stage']}" if attention.get("stage") else ""
            lines.append(
                f"  attention: {attention['kind']}{where}: {attention['message']}"
            )
        stages = " ".join(f"{stage['id']}={stage['status']}" for stage in item["stages"])
        lines.append(f"  stages: {stages}")
        published = item.get("published") or {}
        issues = published.get("issues") or []
        if issues:
            refs = ", ".join(f"{entry['id']} #{entry['number']}" for entry in issues)
            lines.append(f"  published: {published.get('repo', '')} {refs}".rstrip())
        for problem in published.get("problems", []):
            lines.append(f"  publish problem: {problem}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planning_dir", type=Path, help="the .sek/planning directory")
    parser.add_argument("--json", action="store_true", dest="as_json", help="print JSON")
    args = parser.parse_args()

    if not args.planning_dir.is_dir():
        print(f"not a directory: {args.planning_dir}", file=sys.stderr)
        return 2
    data = collect(args.planning_dir)
    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(render_text(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
