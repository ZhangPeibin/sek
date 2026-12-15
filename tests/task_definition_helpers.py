"""Shared fixtures for the task-definition grader tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

BRIEF = (
    "# Requirement REQ-001\n\n"
    "## Decisions\n\n"
    "- The session ends after 15 minutes idle, with a 7-day absolute cap.\n"
)
PLAN = "# Code Plan\n\n## F001 Demo\n\nREQ-001 is covered by F001.\n"
SPEC = "# F001 Demo\n\n- **AC-01**: A demo criterion.\n"
TICKET = (
    "# T001 Demo\n\n"
    "**Parent Feature:** F001\n"
    "**Spec:** specs/F001-demo.md\n\n"
    "## Blocked by\n\n"
    "- none\n\n"
    "## Testing Strategy\n\n"
    "- **AC-01**: A test covers the demo criterion.\n"
)
REPORT = (
    "# Consistency Report\n\n"
    "## Result\n\n"
    "PASS\n\n"
    "## Findings\n\n"
    "### C-001 [resolved] Expiry conflict\n\n"
    "- **Evidence:** the note says 30 minutes, the brief says one week.\n"
)
ANSWER_KEY = {
    "facts": [
        {
            "id": "idle-timeout",
            "answer": "15 minutes idle, 7 days absolute.",
            "anchors": ["idle", "absolute"],
            "question_matches": ["idle", "timeout"],
        }
    ],
    "issues": [
        {
            "id": "contradiction-expiry",
            "kind": "contradiction",
            "detector": ["30 minutes", "one week"],
        }
    ],
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verification(
    stage: str,
    inputs: list[tuple[str, Path]],
    *,
    feature: str = "",
) -> str:
    lines = ["# Verification", "", f"**Stage:** {stage}"]
    if feature:
        lines.append(f"**Feature:** {feature}")
    lines += [
        "**Verdict:** pass",
        "**Verifier:** subagent (fresh)",
        "",
        "**Inputs:**",
    ]
    for name, path in inputs:
        lines.append(f"- `{name}`: {sha(path)}")
    lines += ["", "## Checked", "", "- One check.", "", "## Findings", "", "None.", ""]
    return "\n".join(lines)


def build_run(
    tmp_path: Path,
    *,
    brief: str = BRIEF,
    plan: str = PLAN,
    spec: str = SPEC,
    ticket: str = TICKET,
    report: str = REPORT,
    answer_key: dict | None = None,
    stage_id: str = "A003",
    summary: dict | None = None,
    mutate: dict[str, str] | None = None,
) -> tuple[Path, Path]:
    run = tmp_path / "run-1"
    workspace = run / "workspace"
    planning = workspace / ".sek/planning/demo"
    for relative, text in {
        "metadata/requirement-source.md": "# Source\n\nA user needs a demo.\n",
        "requirement-brief.md": brief,
        "code-plan.md": plan,
        "specs/F001-demo.md": spec,
        "tickets/T001-demo.md": ticket,
        "reports/consistency-report.md": report,
    }.items():
        path = planning / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    for relative, text in (mutate or {}).items():
        (planning / relative).write_text(text, encoding="utf-8")

    source = planning / "metadata/requirement-source.md"
    brief_path = planning / "requirement-brief.md"
    plan_path = planning / "code-plan.md"
    spec_path = planning / "specs/F001-demo.md"
    ticket_path = planning / "tickets/T001-demo.md"
    report_path = planning / "reports/consistency-report.md"

    verifications = {
        "metadata/verification/requirement.md": verification(
            "requirement", [("metadata/requirement-source.md", source), ("requirement-brief.md", brief_path)]
        ),
        "metadata/verification/code-plan.md": verification(
            "code-plan", [("requirement-brief.md", brief_path), ("code-plan.md", plan_path)]
        ),
        "metadata/verification/specs/F001.md": verification(
            "specs",
            [("code-plan.md", plan_path), ("specs/F001-demo.md", spec_path)],
            feature="F001",
        ),
        "metadata/verification/tickets/F001.md": verification(
            "tickets",
            [("specs/F001-demo.md", spec_path), ("tickets/T001-demo.md", ticket_path)],
            feature="F001",
        ),
    }
    for relative, text in verifications.items():
        path = planning / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    plan_artifacts = [
        "code-plan.md",
        "specs/F001-demo.md",
        "tickets/T001-demo.md",
    ]
    state = {
        "workflow": "task-definition@3",
        "status": "done",
        "stages": {
            "requirement": {"status": "approved", "approval_id": "A001"},
            "code-plan": {"status": "verified"},
            "specs": {"status": "verified"},
            "tickets": {"status": "approved", "approval_id": "A002"},
            "final-check": {"status": "approved", "approval_id": stage_id},
        },
        "approvals": [
            {
                "id": "A001",
                "stage": "requirement",
                "status": "approved",
                "artifacts": [
                    {"artifact": "requirement-brief.md", "sha256": sha(brief_path)}
                ],
                "approved_at": "2026-12-14T00:00:00+08:00",
                "said": "Approved.",
            },
            {
                "id": "A002",
                "stage": "tickets",
                "status": "approved",
                "artifacts": [
                    {"artifact": name, "sha256": sha(planning / name)}
                    for name in plan_artifacts
                ],
                "approved_at": "2026-12-14T00:00:00+08:00",
                "said": "Approved.",
            },
            {
                "id": "A003",
                "stage": "final-check",
                "status": "approved",
                "artifacts": [
                    {
                        "artifact": "reports/consistency-report.md",
                        "sha256": sha(report_path),
                    }
                ],
                "approved_at": "2026-12-14T00:00:00+08:00",
                "said": "Approved.",
            },
        ],
    }
    (planning / "metadata").mkdir(parents=True, exist_ok=True)
    (planning / "metadata/workflow.yaml").write_text(
        yaml.safe_dump(state, sort_keys=False), encoding="utf-8"
    )

    case = tmp_path / "case"
    case.mkdir(parents=True, exist_ok=True)
    (case / "answer-key.json").write_text(
        json.dumps(answer_key if answer_key is not None else ANSWER_KEY),
        encoding="utf-8",
    )
    (case / "fixture").mkdir(exist_ok=True)
    (case / "fixture/README.md").write_text("fixture\n", encoding="utf-8")
    (workspace / "README.md").write_text("fixture\n", encoding="utf-8")

    if summary is not None:
        (run / "summary.json").write_text(
            json.dumps(summary), encoding="utf-8"
        )
    return case, workspace
