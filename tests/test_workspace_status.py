from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_plan_it_checks import (
    COMPACT_TICKET,
    SPEC,
    TICKET,
    build_workspace,
    verification_text,
    write,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "plan-it" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import workspace_status  # noqa: E402

STAGES = ("requirement", "code-plan", "specs", "tickets", "final-check")


def pending_state() -> str:
    lines = [
        "workflow: plan-it@3",
        "status: in-progress",
        "publish: local",
        "stages:",
    ]
    for stage in STAGES:
        lines.extend([f"  {stage}:", "    status: pending"])
    lines.append("approvals:")
    return "\n".join(lines) + "\n"


def empty_workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / ".sek" / "planning" / "login"
    write(workspace / "metadata/workflow.yaml", pending_state())
    return workspace


def test_done_workspace_status(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    data = workspace_status.collect(workspace.parent)

    assert data["schema"] == 1
    [item] = data["workspaces"]
    assert item["slug"] == "login"
    assert item["workflow"] == "plan-it@3"
    assert item["publish"] == "local"
    assert item["status"] == "done"
    assert item["current_stage"] == "done"
    assert item["attention"] is None
    assert item["problems"] == []
    assert item["requirement"] == "REQ-001"
    assert item["title"].startswith("Requirement REQ-001")
    assert item["goal"] == "Users can sign in with an email and password."
    assert item["updated_at"].endswith("Z")
    assert data["summary"] == {
        "workspaces": 1,
        "by_status": {"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
        "attention": 0,
        "features": 1,
        "tickets": 1,
        "published_issues": 0,
    }
    assert item["features"] == [
        {
            "id": "F001",
            "title": "Password login",
            "goal": "A user can sign in with email and password.",
            "spec_ready": True,
            "tickets": ["T001"],
        }
    ]
    assert item["tickets"] == [
        {
            "id": "T001",
            "title": "Password login",
            "scope": "Email and password sign-in.",
            "feature": "F001",
            "status": "pending",
            "blocked_by": [],
            "acceptance": {"checked": 0, "total": 2},
            "acceptance_criteria": [
                "AC-01 A valid email and password opens the workspace. - demonstrated by: the login screen",
                "AC-02 A wrong password keeps the user signed out. - demonstrated by: the login screen",
            ],
            "issue": None,
        }
    ]

    stages = {stage["id"]: stage for stage in item["stages"]}
    assert list(stages) == list(STAGES)
    assert stages["requirement"]["source"] is True
    assert stages["requirement"]["status"] == "approved"
    assert stages["requirement"]["gate"] == "approval"
    assert stages["requirement"]["approval"]["ids"] == ["A001"]
    assert stages["code-plan"]["status"] == "verified"
    assert stages["specs"]["status"] == "verified"
    assert stages["specs"]["artifacts"] == ["specs/F001-login.md"]
    assert stages["tickets"]["status"] == "approved"
    assert stages["final-check"]["status"] == "approved"


def test_acceptance_scope_reads_only_the_declared_spec_and_keeps_plan_counts(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "specs/F002-export.md", SPEC.replace("F001", "F002").replace(
        "A wrong password keeps the user signed out.", "导出成功。"
    ).replace("**AC-02**:", "`AC-02`："))
    write(workspace / "tickets/T002-export.md", COMPACT_TICKET.replace(
        "F001-login", "F002-export"
    ).replace("F001", "F002").replace("T001", "T002").replace("- [ ] AC-01", ""))
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    first, second = item["tickets"]
    assert "导出" not in str(first["acceptance_criteria"])
    assert second["acceptance_criteria"] == ["AC-02 导出成功。 - demonstrated by: the login screen"]
    assert second["acceptance"] == {"checked": 1, "total": 1}
    assert "implementation" not in second


@pytest.mark.parametrize("case", [
    "wrong-parent", "wrong-feature", "wrong-title", "two-specs", "duplicate-ticket", "duplicate-reference",
    "ambiguous-spec",
    "duplicate-definition", "duplicate-section", "missing-reference", "linked-spec",
])
def test_ambiguous_criteria_are_not_exposed(tmp_path: Path, case: str) -> None:
    workspace = build_workspace(tmp_path)
    path = workspace / "specs/F001-login.md"
    spec, ticket = SPEC, COMPACT_TICKET
    if case == "wrong-parent":
        ticket = ticket.replace("Feature:** F001", "Feature:** F002")
    elif case == "wrong-feature":
        spec = spec.replace("Feature:** F001", "Feature:** F002")
    elif case == "wrong-title":
        spec = spec.replace("Spec F001:", "Spec F002:")
    elif case == "ambiguous-spec":
        ticket = ticket.replace("login.md`", "login.md` `specs/F002-export.md`")
    elif case == "two-specs":
        write(workspace / "specs/F001-other.md", spec)
    elif case == "duplicate-ticket":
        write(workspace / "tickets/T001-other.md", ticket)
    elif case == "duplicate-reference":
        ticket += "- [ ] AC-01\n"
    elif case == "duplicate-definition":
        spec = spec.replace("## Testing Decisions", "- AC-01: Another definition.\n## Testing Decisions")
    elif case == "duplicate-section":
        spec += "\n## Acceptance Criteria\n- AC-01: Another definition.\n"
    elif case == "missing-reference":
        ticket = ticket.replace("AC-02", "AC-99")
    elif case == "linked-spec":
        destination = tmp_path / "outside.md"
        path.rename(destination)
        path.symlink_to(destination)
    if case != "linked-spec":
        write(path, spec)
    write(workspace / "tickets/T001-login.md", ticket)
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    assert item["tickets"] and all("acceptance_criteria" not in t for t in item["tickets"])


@pytest.mark.parametrize("template", [TICKET, COMPACT_TICKET.replace("AC-01", "AC-01 passes.")])
def test_acceptance_scope_sanitizes_spec_text_and_ignores_inline_prose(
    tmp_path: Path, template: str,
) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "specs/F001-login.md", SPEC.replace(
        "A valid email", "token=private-value"
    ).replace("A wrong password", "A wrong\x1bpassword"))
    write(workspace / "tickets/T001-login.md", template.replace("passes.", "token=private-value"))
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    criteria = item["tickets"][0]["acceptance_criteria"]
    assert criteria[0] == "AC-01 已隐藏"
    assert criteria[1].startswith("AC-02 A wrong password")
    assert "private-value" not in str(criteria)


def test_fresh_workspace_is_pending_at_requirement(tmp_path: Path) -> None:
    workspace = empty_workspace(tmp_path)
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "in-progress"
    assert item["current_stage"] == "requirement"
    assert item["attention"] is None
    [requirement] = item["stages"][:1]
    assert requirement["status"] == "pending"
    assert requirement["source"] is False
    assert requirement["checks"]


def test_ready_gate_awaits_approval(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    requirement = item["stages"][0]
    assert requirement["status"] == "awaiting-approval"
    assert item["current_stage"] == "requirement"
    assert item["attention"] == {
        "kind": "approval",
        "stage": "requirement",
        "approval_name": "Requirement",
        "message": "Requirement is ready for approval",
    }


def test_failed_verification_needs_attention(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    write(
        workspace / "metadata/verification/requirement.md",
        verification_text(
            workspace,
            "requirement",
            ["metadata/requirement-source.md", "requirement-brief.md"],
            verdict="fix",
            findings="- [L2] The brief omits the timeout decision.",
        ),
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    requirement = item["stages"][0]
    assert requirement["verification_failed"] is True
    assert requirement["status"] == "needs-attention"
    assert item["current_stage"] == "requirement"
    assert item["attention"]["kind"] == "verification"
    assert item["attention"]["stage"] == "requirement"
    assert "verdict is fix" in item["attention"]["message"]


def test_changed_input_goes_stale(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    plan = workspace / "code-plan.md"
    plan.write_text(plan.read_text(encoding="utf-8") + "\nExtra line.\n", encoding="utf-8")
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    code_plan = item["stages"][1]
    assert code_plan["stale"] is True
    assert code_plan["status"] == "needs-attention"
    assert item["attention"]["kind"] == "stale"
    assert item["attention"]["stage"] == "code-plan"
    assert "hash mismatch" in item["attention"]["message"]


def test_done_workspace_with_changed_artifact_is_invalid_done(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    plan = workspace / "code-plan.md"
    plan.write_text(plan.read_text(encoding="utf-8") + "\nExtra line.\n", encoding="utf-8")
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "invalid-done"
    assert item["attention"]["kind"] == "invalid"
    assert item["problems"]
    code_plan = item["stages"][1]
    assert code_plan["status"] == "needs-attention"
    assert code_plan["stale"] is True


def test_missing_artifact_is_reported(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "requirement-brief.md").unlink()
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "invalid-done"
    assert item["attention"]["kind"] == "invalid"
    requirement = item["stages"][0]
    assert requirement["status"] == "needs-attention"
    assert any("requirement-brief.md" in problem for problem in requirement["checks"])


def test_unsupported_workflow_is_invalid(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    state = workspace / "metadata/workflow.yaml"
    state.write_text(
        state.read_text(encoding="utf-8").replace(
            "workflow: plan-it@3", "workflow: plan-it@2", 1
        ),
        encoding="utf-8",
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "invalid"
    assert item["attention"]["kind"] == "invalid"
    assert any("unsupported workflow" in problem for problem in item["problems"])


def test_published_issues_are_listed(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/github.json",
        json.dumps(
            {
                "repo": "ZhangPeibin/sek",
                "issues": {
                    "ticket:T001": {"number": 13, "body_sha256": "b"},
                    "spec:F001": {"number": 12, "body_sha256": "a"},
                },
            }
        ),
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["published"] == {
        "repo": "ZhangPeibin/sek",
        "issues": [
            {"kind": "spec", "id": "F001", "number": 12},
            {"kind": "ticket", "id": "T001", "number": 13},
        ],
        "problems": [],
    }


def test_invalid_publish_state_is_reported_without_failing_status(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/github.json", "{not json")
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "done"
    assert item["published"]["issues"] == []
    assert item["published"]["problems"]


def test_hierarchy_features_tickets_statuses_and_published_issues(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    write(
        workspace / "specs/F002-extra.md",
        "# Feature Spec F002: Extra feature\n\n**Feature:** F002\n**Requirement:** REQ-001\n",
    )
    ticket = (workspace / "tickets/T001-login.md").read_text(encoding="utf-8")
    ticket = ticket.replace("- [ ] AC-01 passes.", "- [x] AC-01 passes.")
    ticket = ticket.replace("- [ ] AC-02 passes.", "- [x] AC-02 passes.")
    write(workspace / "tickets/T001-login.md", ticket)
    write(
        workspace / "tickets/T002-extra.md",
        "# T002 — Extra ticket\n\n"
        "**Parent Feature:** F002 Extra feature\n"
        "**Spec:** `specs/F002-extra.md`\n\n"
        "## Blocked by\n\n- T001 — needs login\n\n"
        "## Acceptance Criteria\n\n- [x] Done.\n- [ ] Open.\n",
    )
    write(
        workspace / "tickets/T003-empty.md",
        "# T003 — No acceptance section\n\n"
        "**Parent Feature:** F002 Extra feature\n"
        "**Spec:** `specs/F002-extra.md`\n\n"
        "## Blocked by\n\n- none\n",
    )
    write(
        workspace / "metadata/github.json",
        json.dumps(
            {
                "repo": "ZhangPeibin/sek",
                "issues": {
                    "spec:F001": {"number": 12, "body_sha256": "a"},
                    "ticket:T001": {"number": 13, "body_sha256": "b"},
                    "ticket:T002": {"number": 14, "body_sha256": "c"},
                },
            }
        ),
    )
    data = workspace_status.collect(workspace.parent)
    [item] = data["workspaces"]

    assert item["features"] == [
        {
            "id": "F001",
            "title": "Password login",
            "goal": "A user can sign in with email and password.",
            "spec_ready": True,
            "tickets": ["T001"],
        },
        {
            "id": "F002",
            "title": "Extra feature",
            "spec_ready": False,
            "tickets": ["T002", "T003"],
        },
    ]
    tickets = {entry["id"]: entry for entry in item["tickets"]}
    assert tickets["T001"]["status"] == "done"
    assert tickets["T001"]["scope"] == "Email and password sign-in."
    assert tickets["T001"]["acceptance"] == {"checked": 2, "total": 2}
    assert tickets["T001"]["issue"] == 13
    assert tickets["T002"] == {
        "id": "T002",
        "title": "Extra ticket",
        "scope": "",
        "feature": "F002",
        "status": "in-progress",
        "blocked_by": ["T001"],
        "acceptance": {"checked": 1, "total": 2},
        "issue": 14,
    }
    assert tickets["T003"]["status"] == "pending"
    assert tickets["T003"]["acceptance"] == {"checked": 0, "total": 0}
    assert tickets["T003"]["issue"] is None
    assert data["summary"]["features"] == 2
    assert data["summary"]["tickets"] == 3
    assert data["summary"]["published_issues"] == 3
    assert data["summary"]["by_status"]["in-progress"] == 1


def test_missing_code_plan_still_reports_spec_features(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    (workspace / "code-plan.md").unlink()
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["features"] == [
        {
            "id": "F001",
            "title": "Password login",
            "goal": "A user can sign in with email and password.",
            "spec_ready": False,
            "tickets": ["T001"],
        }
    ]

    empty = empty_workspace(tmp_path / "none")
    [empty_item] = workspace_status.collect(empty.parent)["workspaces"]
    assert empty_item["features"] == []
    assert empty_item["tickets"] == []
    assert workspace_status.collect(empty.parent)["summary"]["features"] == 0


def test_spec_ready_is_false_when_verification_does_not_pass(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    write(
        workspace / "metadata/verification/specs/F001.md",
        verification_text(
            workspace,
            "specs",
            ["code-plan.md", "specs/F001-login.md"],
            feature="F001",
            verdict="fix",
            findings="- [L2] Missing behavior.",
        ),
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    assert item["features"][0]["spec_ready"] is False


def test_ticket_without_heading_or_parent_is_still_reported(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "metadata/workflow.yaml", pending_state())
    write(
        workspace / "tickets/T004-weird.md",
        "No heading.\n\n**Spec:** `specs/F001-login.md`\n",
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    tickets = {entry["id"]: entry for entry in item["tickets"]}
    assert tickets["T004"]["title"] == ""
    assert tickets["T004"]["feature"] == ""
    assert tickets["T004"]["status"] == "pending"
    assert tickets["T004"]["acceptance"] == {"checked": 0, "total": 0}


def test_script_json_entry(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    completed = subprocess.run(
        [sys.executable, str(SCRIPTS / "workspace_status.py"), str(workspace.parent), "--json"],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    data = json.loads(completed.stdout)
    assert data["schema"] == 1
    assert [item["slug"] for item in data["workspaces"]] == ["login"]

    missing = subprocess.run(
        [sys.executable, str(SCRIPTS / "workspace_status.py"), str(tmp_path / "nope"), "--json"],
        capture_output=True,
        text=True,
    )
    assert missing.returncode == 2
    assert "not a directory" in missing.stderr


def test_implementation_agents_are_exposed_on_tickets(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/implementation.json",
        json.dumps(
            {
                "schema": 1,
                "status": "in-progress",
                "tickets": {
                    "T001": {
                        "status": "verified",
                        "attempts": 0,
                        "commit": "abc123",
                        "implemented_by": "build / model-a",
                        "verified_by": "verify / model-b",
                    }
                },
            }
        ),
    )
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    tickets = {entry["id"]: entry for entry in item["tickets"]}
    assert tickets["T001"]["implemented_by"] == "build / model-a"
    assert tickets["T001"]["verified_by"] == "verify / model-b"
    assert item["implementation"]["verified"] == 1


def test_stage_actors_and_verifiers_are_exposed(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    path = workspace / "metadata/workflow.yaml"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "  requirement:\n    status: approved\n",
        "  requirement:\n    status: approved\n"
        '    written_by: "build / model-a"\n'
        '    checked_by: "verify / model-b"\n',
        1,
    )
    path.write_text(text, encoding="utf-8")
    [item] = workspace_status.collect(workspace.parent)["workspaces"]
    stages = {stage["id"]: stage for stage in item["stages"]}
    assert stages["requirement"]["written_by"] == "build / model-a"
    assert stages["requirement"]["checked_by"] == "verify / model-b"
    assert stages["requirement"]["verification"]["records"][0]["verifier"] == (
        "subagent (fresh)"
    )
