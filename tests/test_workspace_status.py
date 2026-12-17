from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from test_task_definition_checks import (
    build_workspace,
    verification_text,
    write,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "task-definition" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import workspace_status  # noqa: E402

STAGES = ("requirement", "code-plan", "specs", "tickets", "final-check")


def pending_state() -> str:
    lines = [
        "workflow: task-definition@3",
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
    assert item["workflow"] == "task-definition@3"
    assert item["publish"] == "local"
    assert item["status"] == "done"
    assert item["current_stage"] == "done"
    assert item["attention"] is None
    assert item["problems"] == []
    assert item["requirement"] == "REQ-001"
    assert item["title"].startswith("Requirement REQ-001")
    assert item["updated_at"].endswith("Z")

    stages = {stage["id"]: stage for stage in item["stages"]}
    assert list(stages) == list(STAGES)
    assert stages["requirement"]["status"] == "approved"
    assert stages["requirement"]["gate"] == "approval"
    assert stages["requirement"]["approval"]["ids"] == ["A001"]
    assert stages["code-plan"]["status"] == "verified"
    assert stages["specs"]["status"] == "verified"
    assert stages["specs"]["artifacts"] == ["specs/F001-login.md"]
    assert stages["tickets"]["status"] == "approved"
    assert stages["final-check"]["status"] == "approved"


def test_fresh_workspace_is_pending_at_requirement(tmp_path: Path) -> None:
    workspace = empty_workspace(tmp_path)
    [item] = workspace_status.collect(workspace.parent)["workspaces"]

    assert item["status"] == "in-progress"
    assert item["current_stage"] == "requirement"
    assert item["attention"] is None
    [requirement] = item["stages"][:1]
    assert requirement["status"] == "pending"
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
            "workflow: task-definition@3", "workflow: task-definition@2", 1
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
