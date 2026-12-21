from __future__ import annotations

import json
import sys
from pathlib import Path

from conftest import Runner
from test_plan_it_checks import build_workspace

ROOT = Path(__file__).resolve().parents[1]
TASK_SCRIPTS = ROOT / "skills" / "plan-it" / "scripts"
if str(TASK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(TASK_SCRIPTS))

import workspace_status  # noqa: E402
from sek import status  # noqa: E402
from sek.tui import metrics, render  # noqa: E402


def _write_state(workspace: Path, payload: object) -> Path:
    path = workspace / "metadata" / "implementation.json"
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _status_data(workspace: Path) -> dict:
    return workspace_status.collect(workspace.parent)


def test_status_absent_state_is_backward_compatible(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    data = workspace_status.workspace_status(workspace)
    assert "implementation" not in data
    assert "implementation" not in data["tickets"][0]
    rendered = status.render_text(
        {
            "schema": 1,
            "project": str(tmp_path),
            "summary": workspace_status.collect(workspace.parent)["summary"],
            "workspaces": [data],
        }
    )
    assert "implementation:" not in rendered


def test_status_json_and_text_include_implementation_progress(
    cli: Runner, capsys
) -> None:
    workspace = build_workspace(cli.project)
    before = {
        path.relative_to(workspace).as_posix(): path.read_bytes()
        for path in workspace.rglob("*")
        if path.is_file() and path.name != "implementation.json"
    }
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {"T001": {"status": "verified", "attempts": 0, "commit": "abc"}},
        },
    )
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [item] = data["workspaces"]
    assert item["status"] == "done"
    assert item["implementation"] == {
        "status": "in-progress",
        "verified": 1,
        "total": 1,
        "problems": [],
        "awaiting_confirmation": False,
    }
    assert item["tickets"][0]["status"] == "pending"
    assert item["tickets"][0]["implementation"] == "verified"

    assert cli.run("status") == 0
    out = capsys.readouterr().out
    assert "login: done REQ-001" in out
    assert "implementation: in-progress verified=1/1" in out
    for relative, content in before.items():
        assert (workspace / relative).read_bytes() == content


def test_status_missing_phase_defaults_pending_and_malformed_is_safe(
    tmp_path: Path, capsys
) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "completed",
            "tickets": {"T999": {"status": "verified"}},
        },
    )
    item = workspace_status.workspace_status(workspace)
    assert item["implementation"]["status"] == "completed"
    assert item["implementation"]["verified"] == 0
    assert item["implementation"]["total"] == 1
    assert item["tickets"][0]["implementation"] == "pending"

    _write_state(workspace, "{bad")
    item = workspace_status.workspace_status(workspace)
    assert item["status"] == "done"
    assert item["implementation"]["status"] == "unknown"
    assert item["implementation"]["verified"] == 0
    assert item["implementation"]["problems"]
    assert item["tickets"][0]["implementation"] == "unknown"
    rendered = status.render_text(
        {
            "schema": 1,
            "project": str(tmp_path),
            "summary": workspace_status.collect(workspace.parent)["summary"],
            "workspaces": [item],
        }
    )
    assert "implementation: unknown verified=0/1 problems:" in rendered
    assert item["problems"] == []

    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {"T001": {"status": "bogus"}},
        },
    )
    item = workspace_status.workspace_status(workspace)
    assert item["implementation"]["status"] == "unknown"
    assert item["implementation"]["verified"] == 0
    assert item["tickets"][0]["implementation"] == "unknown"


def test_tui_renders_implementation_summary_phases_and_board(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    data = _status_data(workspace)
    assert "Implementation" not in render.plain_text(
        render.detail_lines(data, "login", width=80)
    )

    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {"T001": {"status": "verified", "attempts": 0, "commit": "abc"}},
        },
    )
    data = _status_data(workspace)
    detail = render.plain_text(render.detail_lines(data, "login", width=80))
    assert "Implementation" in detail
    assert "in-progress" in detail
    assert "1/1 verified" in detail
    assert "impl: verified" in detail

    board = render.plain_text(render.board_lines(data, "login", width=90))
    assert "✓ verified" in board

    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="login",
            width=140,
            height=40,
        )
    )
    assert "Implementation" in screen
    assert "in-progress" in screen
    assert "1/1 verified" in screen


def test_tui_missing_and_malformed_state_and_sanitization(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(workspace, "{bad")
    data = _status_data(workspace)
    detail = render.plain_text(render.detail_lines(data, "login", width=80))
    assert "unavailable/problem" in detail
    assert "impl: unknown" in detail
    board = render.plain_text(render.board_lines(data, "login", width=90))
    assert "? unknown" in board
    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="login",
            width=140,
            height=40,
        )
    )
    assert "unavailable/problem" in screen

    crafted = _status_data(workspace)
    crafted["workspaces"][0]["implementation"] = {
        "status": "unknown",
        "verified": 0,
        "total": 1,
        "problems": ["bad\x1b[31mproblem\x07"],
    }
    detail = render.plain_text(render.detail_lines(crafted, "login", width=80))
    assert "\x1b" not in detail and "\x07" not in detail
    assert "bad [31mproblem" in detail

    status_text = status.render_text(
        {
            "schema": 1,
            "project": str(tmp_path),
            "summary": workspace_status.collect(workspace.parent)["summary"],
            "workspaces": crafted["workspaces"],
        }
    )
    assert "\x1b" not in status_text and "\x07" not in status_text
    assert "implementation: unknown" in status_text

    screen = render.plain_text(
        render.render_screen(
            crafted,
            project="/tmp/project",
            selected_slug="login",
            width=80,
            height=30,
        )
    )
    assert "Implementation" in screen
    for width, height in ((1, 1), (10, 4), (40, 10), (100, 24)):
        lines = render.render_screen(
            crafted,
            project="/tmp/project",
            selected_slug="login",
            width=width,
            height=height,
        )
        assert len(lines) == height


def test_status_accepts_verifying_phase_and_execution_facts(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "started_at": "2026-12-22T10:00:00Z",
            "tickets": {
                "T001": {
                    "status": "verifying",
                    "attempts": 0,
                    "started_at": "2026-12-22T10:00:00Z",
                    "verification_started_at": "2026-12-22T10:05:00Z",
                    "updated_at": "2026-12-22T10:05:00Z",
                }
            },
            "events": [
                {
                    "type": "verification_start",
                    "timestamp": "2026-12-22T10:05:00Z",
                    "ticket": "T001",
                    "attempt": 0,
                }
            ],
        },
    )
    item = workspace_status.workspace_status(workspace)
    assert item["implementation"]["problems"] == []
    assert item["implementation"]["status"] == "in-progress"
    assert item["tickets"][0]["implementation"] == "verifying"


def test_implementation_state_exposes_ticket_flow_details(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "awaiting_confirmation": False,
            "tickets": {
                "T001": {
                    "status": "verified",
                    "attempts": 0,
                    "commit": "abcdef1234567890",
                }
            },
        },
    )
    item = workspace_status.workspace_status(workspace)
    assert item["implementation"]["awaiting_confirmation"] is False
    assert item["tickets"][0]["implementation"] == "verified"
    assert item["tickets"][0]["implementation_commit"] == "abcdef1234567890"
    assert item["tickets"][0]["implementation_attempts"] == 0


def test_tui_feature_completion_flow_uses_implementation_phases() -> None:
    def ticket(ticket_id: str, **extra) -> dict:
        data = {
            "id": ticket_id,
            "title": f"Ticket {ticket_id}",
            "feature": "F001",
            "status": "pending",
            "blocked_by": [],
            "acceptance": {"checked": 0, "total": 2},
            "issue": None,
        }
        data.update(extra)
        return data

    workspace = {
        "slug": "demo",
        "title": "Demo requirement",
        "requirement": "REQ-001",
        "status": "done",
        "current_stage": "done",
        "attention": None,
        "stages": [
            {"id": "requirement", "status": "approved"},
            {"id": "code-plan", "status": "verified"},
            {"id": "specs", "status": "verified"},
            {"id": "tickets", "status": "approved"},
            {"id": "final-check", "status": "approved"},
        ],
        "features": [
            {
                "id": "F001",
                "title": "Pricing flow",
                "spec_ready": True,
                "tickets": ["T001", "T002"],
            },
            {
                "id": "F002",
                "title": "Pending feature",
                "spec_ready": True,
                "tickets": ["T003"],
            },
        ],
        "tickets": [
            ticket(
                "T001",
                implementation="verified",
                implementation_commit="abcdef1234567890",
                implementation_attempts=0,
            ),
            ticket(
                "T002",
                implementation="failed",
                implementation_attempts=1,
                implementation_note="full suite fails in tax",
            ),
            ticket("T003", implementation="pending"),
        ],
        "implementation": {
            "status": "in-progress",
            "verified": 1,
            "total": 3,
            "problems": [],
            "awaiting_confirmation": False,
        },
        "published": None,
        "updated_at": "2026-12-21T10:00:00Z",
    }
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": 1,
            "by_status": {"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            "attention": 0,
            "features": 2,
            "tickets": 3,
            "published_issues": 0,
        },
        "workspaces": [workspace],
    }

    assert metrics.uses_implementation(workspace) is True
    assert metrics.ticket_counts(workspace) == {
        "total": 3,
        "pending": 1,
        "in-progress": 0,
        "done": 1,
        "verified": 1,
        "failed": 1,
        "blocked": 0,
    }
    columns = metrics.ticket_columns(workspace)
    assert [(status, [item["id"] for item in items]) for status, _, items in columns] == [
        ("pending", ["T003"]),
        ("in-progress", []),
        ("verified", ["T001"]),
        ("failed", ["T002"]),
        ("blocked", []),
    ]
    assert metrics.feature_implementation(workspace, ["T001", "T002"]) == {
        "status": "failed",
        "verified": 1,
        "failed": 1,
        "blocked": 0,
        "pending": 0,
        "in_progress": 0,
        "total": 2,
    }
    assert metrics.feature_implementation(workspace, ["T003"]) == {
        "status": "pending",
        "verified": 0,
        "failed": 0,
        "blocked": 0,
        "pending": 1,
        "in_progress": 0,
        "total": 1,
    }
    features = metrics.features_with_progress(workspace)
    assert features[0]["done"] == 1
    assert features[0]["implementation"] == "failed"
    assert features[1]["implementation"] == "pending"

    detail = render.plain_text(render.detail_lines(data, "demo", width=100))
    assert "Implementation  in-progress   1/3 verified" in detail
    assert "F001  Pricing flow" in detail
    assert "impl: failed" in detail
    assert "1/2 verified" in detail
    assert "flow: Spec ✓ → Tickets 0/2 → Implement 1/2 → Confirm pending" in detail
    assert "impl: verified commit abcdef12" in detail
    assert "impl: failed attempts 1" in detail
    assert "impl note: full suite fails in tax" in detail
    assert "F002  Pending feature" in detail
    assert "impl: pending" in detail

    board = render.plain_text(render.board_lines(data, "demo", width=140))
    for label in ("Pending", "In Progress", "Verified", "Failed", "Blocked"):
        assert label in board
    assert "1/3 tickets verified" in board
    assert "✓ verified" in board
    assert "✗ failed" in board
    assert "commit abcdef12" in board

    flow = render.plain_text(render.graph_lines(data, "demo", width=100))
    assert "commit abcdef12" in flow
    assert "failed" in flow

    overview = render.plain_text(render.overview_lines(data, "demo", width=140))
    assert "Pricing flow" in overview
    assert "failed" in overview
    assert "1/2" in overview


def test_tui_feature_flow_shows_awaiting_confirmation(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "awaiting_confirmation": True,
            "tickets": {
                "T001": {
                    "status": "verified",
                    "attempts": 0,
                    "commit": "abc1234",
                }
            },
        },
    )
    data = _status_data(workspace)
    assert data["workspaces"][0]["implementation"]["awaiting_confirmation"] is True
    detail = render.plain_text(render.detail_lines(data, "login", width=100))
    assert "awaiting confirmation" in detail
    assert "impl: awaiting-confirmation" in detail
    assert (
        "flow: Spec ✓ → Tickets 0/1 → Implement 1/1 → Confirm awaiting"
        in detail
    )
    board = render.plain_text(render.board_lines(data, "login", width=120))
    assert "1/1 tickets verified" in board
