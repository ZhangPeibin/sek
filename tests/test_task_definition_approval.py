from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/task-definition/scripts"))

import check_state  # noqa: E402
import record_approval  # noqa: E402
from test_task_definition_checks import STAGES, build_workspace  # noqa: E402


def pending_state() -> str:
    lines = ["workflow: task-definition@3", "status: in-progress", "stages:"]
    for name in STAGES:
        lines.extend([f"  {name}:", "    status: pending"])
    lines.append("approvals:")
    return "\n".join(lines) + "\n"


def test_record_all_three_gates(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(pending_state(), encoding="utf-8")

    assert record_approval.record(workspace, "requirement", "A001", "The requirement is right.") == []
    assert record_approval.record(workspace, "tickets", "A002", "The plan is right.") == []
    assert record_approval.record(workspace, "final-check", "A003", "The report is fine.") == []

    text = (workspace / "metadata/workflow.yaml").read_text(encoding="utf-8")
    assert "approval_id: A001" in text
    assert "approval_id: A002" in text
    assert "approval_id: A003" in text
    assert text.count("status: verified") == 2
    assert 'artifact: "code-plan.md"' in text
    assert 'artifact: "specs/F001-login.md"' in text
    assert 'artifact: "tickets/T001-login.md"' in text

    (workspace / "metadata/workflow.yaml").write_text(
        text.replace("status: in-progress", "status: done", 1),
        encoding="utf-8",
    )
    assert check_state.check(workspace) == []


def test_record_refuses_a_done_workspace(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    problems = record_approval.record(workspace, "requirement", "A004", "ok")
    assert problems == ["workspace is done; reopen it with a Change Proposal first"]


def test_record_enforces_gate_order(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(pending_state(), encoding="utf-8")

    problems = record_approval.record(workspace, "tickets", "A002", "ok")
    assert problems == ["the Requirement gate is not approved"]
    problems = record_approval.record(workspace, "final-check", "A003", "ok")
    assert problems == ["the Requirement gate is not approved"]


def test_record_refuses_without_verification(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(pending_state(), encoding="utf-8")
    (workspace / "metadata/verification/requirement.md").unlink()

    problems = record_approval.record(workspace, "requirement", "A001", "ok")
    assert any("metadata/verification/requirement.md: missing" in problem for problem in problems)


def test_invalidate_clears_the_stage(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    text = (workspace / "metadata/workflow.yaml").read_text(encoding="utf-8")
    (workspace / "metadata/workflow.yaml").write_text(
        text.replace("status: done", "status: in-progress", 1),
        encoding="utf-8",
    )
    assert record_approval.invalidate(workspace, "A002", "The Spec changed.") == []

    text = (workspace / "metadata/workflow.yaml").read_text(encoding="utf-8")
    assert "status: invalidated" in text
    assert "invalidated_by:" in text
    assert "  tickets:\n    status: pending" in text
    assert "approval_id: A002" not in text


def test_record_drops_old_stage_artifacts(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    text = pending_state().replace(
        "  code-plan:\n    status: pending",
        "  code-plan:\n    status: pending\n    artifacts:\n      - code-plan.md",
    )
    (workspace / "metadata/workflow.yaml").write_text(text, encoding="utf-8")

    assert record_approval.record(workspace, "requirement", "A001", "ok") == []
    assert record_approval.record(workspace, "tickets", "A002", "ok") == []
    assert record_approval.record(workspace, "final-check", "A003", "ok") == []

    text = (workspace / "metadata/workflow.yaml").read_text(encoding="utf-8")
    assert "  code-plan:\n    status: verified\n" in text
    (workspace / "metadata/workflow.yaml").write_text(
        text.replace("status: in-progress", "status: done", 1),
        encoding="utf-8",
    )
    assert check_state.check(workspace) == []
