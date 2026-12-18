from __future__ import annotations

from sek.tui import render


def workflow_workspace(**overrides) -> dict:
    data = {
        "slug": "alpha",
        "title": "Alpha requirement",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": [
            {
                "id": "requirement",
                "gate": "approval",
                "approval_name": "Requirement",
                "status": "approved",
                "approval": {
                    "ids": ["A001"],
                    "approved_at": "2026-12-17T19:44:51+08:00",
                    "problems": [],
                },
                "verification": {"records": [], "problems": []},
                "artifacts": ["requirement-brief.md"],
                "stale": False,
                "verification_failed": False,
            },
            {
                "id": "code-plan",
                "gate": "verify",
                "approval_name": "",
                "status": "verified",
                "approval": None,
                "verification": {
                    "records": [{"path": "metadata/verification/code-plan.md", "verdict": "pass"}],
                    "problems": [],
                },
                "artifacts": ["code-plan.md"],
                "stale": False,
                "verification_failed": False,
            },
            {
                "id": "specs",
                "gate": "verify",
                "approval_name": "",
                "status": "verified",
                "approval": None,
                "verification": {
                    "records": [{"path": "metadata/verification/specs/F001.md", "verdict": "pass"}],
                    "problems": [],
                },
                "artifacts": ["specs/F001-alpha.md"],
                "stale": True,
                "verification_failed": False,
            },
            {
                "id": "tickets",
                "gate": "approval",
                "approval_name": "Plan",
                "status": "awaiting-approval",
                "approval": None,
                "verification": {"records": [], "problems": []},
                "artifacts": ["tickets/T001-alpha.md", "tickets/T002-alpha.md"],
                "stale": False,
                "verification_failed": False,
            },
            {
                "id": "final-check",
                "gate": "approval",
                "approval_name": "Report",
                "status": "pending",
                "approval": None,
                "verification": {"records": [], "problems": []},
                "artifacts": [],
                "stale": False,
                "verification_failed": False,
            },
        ],
        "features": [],
        "tickets": [],
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(overrides)
    return data


def data_for(workspace: dict) -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": 1,
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 1, "invalid": 0},
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
        "workspaces": [workspace],
    }


def test_workflow_wide_renders_pipeline_gates_records_and_artifacts() -> None:
    data = data_for(workflow_workspace())
    lines = render.detail_lines(data, "alpha", width=100)
    text = render.plain_text(lines)
    assert "Workflow  3/5 complete" in text
    for expected in (
        "Requirement",
        "Code Plan",
        "Specs",
        "Tickets",
        "Final Check",
        "APPROVAL",
        "VERIFY",
        "awaiting-approval",
        "pending",
        "A001 · 12-17",
        "pass",
        "stale",
        "2 files",
        "1 file",
        "—",
    ):
        assert expected in text
    assert "stale" in text
    stale_spans = [
        span for line in lines for span in line if span.text == "stale"
    ]
    assert stale_spans and all(span.style == "red" for span in stale_spans)
    current_labels = [
        span for line in lines for span in line if span.text == "Tickets"
    ]
    assert any(span.style == "accent" for span in current_labels)


def test_workflow_narrow_renders_vertical_stepper() -> None:
    data = data_for(workflow_workspace())
    text = render.plain_text(render.detail_lines(data, "alpha", width=70))
    assert "Workflow  3/5 complete" in text
    assert "▸" in text
    assert "A001 · 12-17 19:44" in text
    assert "APPROVAL" in text and "VERIFY" in text
    assert "stale" in text
    assert "2 files" in text
    assert "│" in text


def test_workflow_marks_failed_verification_and_empty_stages() -> None:
    workspace = workflow_workspace()
    workspace["stages"][1]["verification_failed"] = True
    workspace["stages"][1]["stale"] = True
    wide = render.plain_text(render.detail_lines(data_for(workspace), "alpha", width=100))
    assert "failed" in wide
    assert "stale" in wide
    narrow = render.plain_text(render.detail_lines(data_for(workspace), "alpha", width=70))
    assert "verify failed" in narrow
    assert "stale" in narrow

    workspace["stages"] = []
    text = render.plain_text(render.detail_lines(data_for(workspace), "alpha", width=100))
    assert "Workflow" in text
    assert "(no stages)" in text
