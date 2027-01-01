from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from conftest import Runner
from test_plan_it_checks import (
    APPROVAL_ARTIFACTS,
    TICKET,
    VERIFICATION_INPUTS,
    build_workspace,
    state_text,
    verification_text,
)

ROOT = Path(__file__).resolve().parents[1]
TASK_SCRIPTS = ROOT / "skills" / "plan-it" / "scripts"
if str(TASK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(TASK_SCRIPTS))

import workspace_status  # noqa: E402
from sek import status  # noqa: E402
from sek.tui import metrics, render, workflow  # noqa: E402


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
        "integration": "pending",
        "confirmation": "unconfirmed",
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


def test_tui_renders_implementation_summary_phases_and_run(tmp_path: Path) -> None:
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

    board = render.plain_text(render.run_lines(data, "login", width=90))
    assert "✓ verified" in board

    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="login",
            width=140,
            height=40,
            active_area="plan",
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
    board = render.plain_text(render.run_lines(data, "login", width=90))
    assert "T001" in board
    assert "Ready" in board
    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="login",
            width=140,
            height=40,
            active_area="plan",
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
            active_area="plan",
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
    lanes = metrics.run_lanes(workspace)
    assert [
        (lane, [item["id"] for item in cards]) for lane, _, cards in lanes
    ] == [
        ("in-progress", []),
        ("verifying", []),
        ("ready", ["T003"]),
        ("failed", ["T002"]),
        ("blocked", []),
        ("verified", ["T001"]),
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

    board = render.plain_text(render.run_lines(data, "demo", width=140))
    for label in (
        "In Progress",
        "Verifying",
        "Ready",
        "Failed / Retry",
        "Blocked",
        "Verified",
    ):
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


def _add_ticket(workspace: Path, ticket_id: str, blocked_by: tuple[str, ...] = ()) -> None:
    if blocked_by:
        blocked = "\n".join(f"- {blocker} — dependency" for blocker in blocked_by)
    else:
        blocked = "- none"
    (workspace / "tickets" / f"{ticket_id}-task.md").write_text(
        f"# {ticket_id} — Ticket {ticket_id}\n\n"
        "**Parent Feature:** F001 Password login\n"
        "**Spec:** `specs/F001-login.md`\n\n"
        f"## Blocked by\n\n{blocked}\n\n"
        "## Acceptance Criteria\n\n- [ ] Done.\n",
        encoding="utf-8",
    )


def test_status_execution_summary_with_mixed_phases_and_dependencies(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    for ticket_id, blocked_by in (
        ("T002", ()),
        ("T003", ()),
        ("T004", ()),
        ("T005", ("T001",)),
        ("T006", ("T999",)),
        ("T007", ()),
        ("T008", ()),
        ("T009", ()),
        ("T010", ("T011",)),
        ("T011", ("T010",)),
        ("T012", ("T003",)),
    ):
        _add_ticket(workspace, ticket_id, blocked_by)
    started = "2026-12-22T10:00:00Z"
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "started_at": started,
            "awaiting_confirmation": False,
            "tickets": {
                "T001": {
                    "status": "verified",
                    "attempts": 0,
                    "commit": "aaa1111",
                    "started_at": "2026-12-22T09:00:00Z",
                    "finished_at": "2026-12-22T09:30:00Z",
                },
                "T002": {
                    "status": "in-progress",
                    "attempts": 1,
                    "commit": "bbb2222",
                    "note": "implementing",
                    "started_at": "2026-12-22T10:00:00Z",
                    "updated_at": "2026-12-22T10:10:00Z",
                },
                "T003": {
                    "status": "verifying",
                    "attempts": 1,
                    "started_at": "2026-12-22T10:01:00Z",
                    "verification_started_at": "2026-12-22T10:05:00Z",
                    "updated_at": "2026-12-22T10:05:00Z",
                },
                "T004": {"status": "pending", "attempts": 1},
                "T005": {"status": "pending", "attempts": 0},
                "T006": {"status": "pending", "attempts": 0},
                "T007": {
                    "status": "failed",
                    "attempts": 2,
                    "commit": "ccc3333",
                    "note": "tests fail",
                    "finished_at": "2026-12-22T10:20:00Z",
                },
                "T008": {"status": "blocked", "attempts": 1, "note": "waiting"},
                "T009": {"status": "pending", "attempts": 0},
                "T010": {"status": "pending", "attempts": 0},
                "T011": {"status": "pending", "attempts": 0},
                "T012": {"status": "pending", "attempts": 0},
            },
            "events": [
                {"type": "workspace_start", "timestamp": started},
                {"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T002", "attempt": 1},
                {"type": "verification_start", "timestamp": "2026-12-22T10:05:00Z", "ticket": "T003", "attempt": 1},
            ],
        },
    )
    item = workspace_status.workspace_status(workspace)
    execution = item["execution"]

    assert execution["started_at"] == started
    assert execution["developing"] == [
        {
            "id": "T002",
            "title": "Ticket T002",
            "phase": "in-progress",
            "attempts": 1,
            "commit": "bbb2222",
            "note": "implementing",
            "started_at": "2026-12-22T10:00:00Z",
            "updated_at": "2026-12-22T10:10:00Z",
        }
    ]
    assert execution["verifying"] == [
        {
            "id": "T003",
            "title": "Ticket T003",
            "phase": "verifying",
            "attempts": 1,
            "started_at": "2026-12-22T10:01:00Z",
            "verification_started_at": "2026-12-22T10:05:00Z",
            "updated_at": "2026-12-22T10:05:00Z",
        }
    ]
    assert execution["retrying"] == [
        {"id": "T004", "title": "Ticket T004", "phase": "pending", "attempts": 1}
    ]
    assert execution["ready"] == ["T005", "T009"]
    assert execution["next"] == "T005"
    assert execution["failed"] == [
        {
            "id": "T007",
            "title": "Ticket T007",
            "phase": "failed",
            "attempts": 2,
            "commit": "ccc3333",
            "note": "tests fail",
            "finished_at": "2026-12-22T10:20:00Z",
        }
    ]
    assert execution["blocked"] == [
        {
            "id": "T008",
            "title": "Ticket T008",
            "phase": "blocked",
            "attempts": 1,
            "note": "waiting",
        }
    ]
    assert execution["awaiting_confirmation"] is False
    assert execution["events"] == [
        {"type": "workspace_start", "timestamp": started},
        {"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T002", "attempt": 1},
        {"type": "verification_start", "timestamp": "2026-12-22T10:05:00Z", "ticket": "T003", "attempt": 1},
    ]
    assert execution["recent_events"] == list(reversed(execution["events"]))

    tickets = {entry["id"]: entry for entry in item["tickets"]}
    assert tickets["T002"]["implementation_started_at"] == "2026-12-22T10:00:00Z"
    assert tickets["T002"]["implementation_updated_at"] == "2026-12-22T10:10:00Z"
    assert tickets["T003"]["implementation_verification_started_at"] == "2026-12-22T10:05:00Z"
    assert tickets["T007"]["implementation_finished_at"] == "2026-12-22T10:20:00Z"
    assert "implementation_started_at" not in tickets["T004"]
    assert "implementation_finished_at" not in tickets["T005"]
    # Existing planning fields stay intact.
    assert tickets["T005"]["blocked_by"] == ["T001"]
    assert tickets["T005"]["status"] == "pending"
    assert item["implementation"]["verified"] == 1
    assert item["implementation"]["total"] == 12


def test_status_execution_summary_all_verified_and_awaiting_confirmation(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "started_at": "2026-12-22T10:00:00Z",
            "awaiting_confirmation": True,
            "tickets": {
                "T001": {
                    "status": "verified",
                    "attempts": 1,
                    "finished_at": "2026-12-22T10:30:00Z",
                }
            },
        },
    )
    item = workspace_status.workspace_status(workspace)
    execution = item["execution"]

    assert execution["developing"] == []
    assert execution["verifying"] == []
    assert execution["retrying"] == []
    assert execution["ready"] == []
    assert execution["next"] is None
    assert execution["failed"] == []
    assert execution["blocked"] == []
    assert execution["awaiting_confirmation"] is True
    assert execution["events"] == []
    assert execution["recent_events"] == []


def test_status_execution_summary_legacy_state_has_no_invented_data(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    _add_ticket(workspace, "T002")
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {
                "T001": {"status": "verified", "attempts": 0},
                "T002": {"status": "pending", "attempts": 0},
            },
        },
    )
    item = workspace_status.workspace_status(workspace)
    execution = item["execution"]

    assert execution["started_at"] is None
    assert execution["awaiting_confirmation"] is False
    assert execution["ready"] == ["T002"]
    assert execution["next"] == "T002"
    assert execution["events"] == []
    assert execution["recent_events"] == []
    assert execution["developing"] == []
    assert execution["verifying"] == []
    tickets = {entry["id"]: entry for entry in item["tickets"]}
    for entry in tickets.values():
        assert "implementation_started_at" not in entry
        assert "implementation_verification_started_at" not in entry
        assert "implementation_finished_at" not in entry
        assert "implementation_updated_at" not in entry


def test_status_execution_summary_omitted_for_malformed_state(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(workspace, "{bad")
    item = workspace_status.workspace_status(workspace)

    assert "execution" not in item
    assert item["status"] == "done"
    assert item["implementation"]["status"] == "unknown"
    assert item["implementation"]["problems"]
    assert item["tickets"][0]["implementation"] == "unknown"


def test_status_execution_summary_treats_invalid_optional_fields_as_absent(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "started_at": "not-a-timestamp",
            "tickets": {
                "T001": {
                    "status": "pending",
                    "attempts": 0,
                    "started_at": "also-bad",
                    "verification_started_at": 42,
                    "finished_at": None,
                    "updated_at": "2026-12-22T10:00:00Z",
                }
            },
            "events": [
                "not an object",
                {"type": "ticket_start", "timestamp": "bad"},
                {
                    "type": "ticket_start",
                    "timestamp": "2026-12-22T10:00:00Z",
                    "ticket": 123,
                    "attempt": -1,
                    "commit": 9,
                    "note": None,
                },
            ],
        },
    )
    item = workspace_status.workspace_status(workspace)
    execution = item["execution"]

    assert item["implementation"]["problems"] == []
    assert execution["started_at"] is None
    assert execution["events"] == [{"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z"}]
    assert item["tickets"][0]["implementation_updated_at"] == "2026-12-22T10:00:00Z"
    assert "implementation_started_at" not in item["tickets"][0]
    assert "implementation_verification_started_at" not in item["tickets"][0]
    assert "implementation_finished_at" not in item["tickets"][0]


def test_status_cli_json_and_text_include_execution_summary(
    cli: Runner, capsys
) -> None:
    workspace = build_workspace(cli.project)
    for ticket_id, blocked_by in (
        ("T002", ()),
        ("T003", ()),
        ("T004", ()),
        ("T005", ("T001",)),
    ):
        _add_ticket(workspace, ticket_id, blocked_by)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "started_at": "2026-12-22T10:00:00Z",
            "tickets": {
                "T001": {"status": "verified", "attempts": 0},
                "T002": {
                    "status": "in-progress",
                    "attempts": 1,
                    "started_at": "2026-12-22T10:00:00Z",
                    "updated_at": "2026-12-22T10:01:00Z",
                },
                "T003": {
                    "status": "verifying",
                    "attempts": 1,
                    "verification_started_at": "2026-12-22T10:02:00Z",
                },
                "T004": {"status": "failed", "attempts": 1},
                "T005": {"status": "blocked", "attempts": 0},
            },
            "events": [
                {"type": "workspace_start", "timestamp": "2026-12-22T10:00:00Z"},
                {"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T002", "attempt": 1},
            ],
        },
    )
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [item] = data["workspaces"]
    execution = item["execution"]
    assert execution["started_at"] == "2026-12-22T10:00:00Z"
    assert [entry["id"] for entry in execution["developing"]] == ["T002"]
    assert [entry["id"] for entry in execution["verifying"]] == ["T003"]
    assert execution["retrying"] == []
    assert execution["ready"] == []
    assert execution["next"] is None
    assert [entry["id"] for entry in execution["failed"]] == ["T004"]
    assert [entry["id"] for entry in execution["blocked"]] == ["T005"]
    assert execution["awaiting_confirmation"] is False
    assert execution["recent_events"][0]["type"] == "ticket_start"
    assert execution["events"][0]["type"] == "workspace_start"
    assert item["implementation"]["verified"] == 1
    assert item["tickets"][0]["status"] == "pending"

    assert cli.run("status") == 0
    out = capsys.readouterr().out
    assert (
        "  execution: started=2026-12-22T10:00:00Z developing=T002 "
        "verifying=T003 next=none failed=T004 blocked=T005" in out
    )
    assert "implementation: in-progress verified=1/5" in out


def test_status_text_shows_execution_line_only_for_implemented_workspaces(
    cli: Runner, capsys, tmp_path: Path
) -> None:
    workspace = build_workspace(cli.project)
    assert cli.run("status") == 0
    out = capsys.readouterr().out
    assert "execution:" not in out

    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {"T001": {"status": "verified", "attempts": 0}},
        },
    )
    assert cli.run("status") == 0
    out = capsys.readouterr().out
    assert (
        "  execution: started=unknown developing=none verifying=none "
        "next=none failed=none blocked=none" in out
    )

    _write_state(workspace, "{bad")
    assert cli.run("status") == 0
    out = capsys.readouterr().out
    assert "execution:" not in out
    assert "implementation: unknown verified=0/1 problems:" in out

    assert workspace_status.render_text(
        workspace_status.collect(workspace.parent)
    ).count("execution:") == 0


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
    board = render.plain_text(render.run_lines(data, "login", width=120))
    assert "1/1 tickets verified" in board


def test_ticket_progress_matches_across_status_outputs(cli: Runner, capsys) -> None:
    workspace = build_workspace(cli.project)
    phases = {
        "T001": ("verified", "✓"),
        "T002": ("in-progress", "◐"),
        "T003": ("verifying", "◐"),
        "T004": ("blocked", "!"),
        "T005": ("failed", "!"),
        "T006": ("pending", "○"),
    }
    for ticket_id in list(phases)[1:]:
        _add_ticket(workspace, ticket_id)
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "in-progress",
            "tickets": {key: {"status": phase} for key, (phase, _) in phases.items()},
        },
    )
    before = {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    source = workspace_status.workspace_status(workspace)
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [item] = data["workspaces"]
    assert item["tickets"] == source["tickets"]
    assert [ticket["id"] for ticket in item["tickets"]] == list(phases)
    assert item["execution"]["events"] == []
    assert item["execution"]["started_at"] is None
    assert cli.run("status") == 0
    text = capsys.readouterr().out
    detail = render.plain_text(render.detail_lines(data, "login", width=100))
    for ticket in item["tickets"]:
        ticket_id = ticket["id"]
        phase, glyph = phases[ticket_id]
        assert ticket["status"] == "pending"
        assert ticket["acceptance"]["checked"] == 0
        assert ticket["implementation"] == phase
        assert "implementation_started_at" not in ticket
        assert f"ticket {ticket_id} {ticket['title']} [{phase}] plan acceptance=0/" in text
        row = next(line for line in detail.splitlines() if f"{glyph} {ticket_id} " in line)
        assert f"impl: {phase}" in row and "plan 0/" in row
    assert {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()} == before


def test_unreadable_state_never_uses_checked_plan_as_progress(cli: Runner, capsys) -> None:
    workspace = build_workspace(cli.project)
    ticket = workspace / "tickets/T001-login.md"
    ticket.write_text(ticket.read_text().replace("[ ]", "[x]"))
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [planned] = data["workspaces"][0]["tickets"]
    assert planned["status"] == "done" and "implementation" not in planned
    assert cli.run("status") == 0
    assert "Password login [done] acceptance=2/2" in capsys.readouterr().out
    assert "✓ T001" in render.plain_text(render.detail_lines(data, "login"))
    board = render.plain_text(render.run_lines(data, "login"))
    assert "✓ done" in board and "Verified" not in board

    _write_state(workspace, "{bad")
    before = {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [item] = data["workspaces"]
    assert item["tickets"][0]["implementation"] == "unknown"
    assert "execution" not in item and item["implementation"]["problems"]
    assert cli.run("status") == 0
    assert "Password login [unknown] plan acceptance=2/2" in capsys.readouterr().out
    detail = render.plain_text(render.detail_lines(data, "login"))
    assert "! T001" in detail and "impl: unknown" in detail
    board = render.plain_text(render.run_lines(data, "login"))
    assert "! unknown" in board and "✓ verified" not in board
    assert {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize(
    ("overall", "last_ticket", "awaiting", "history", "integration", "confirmation"),
    [
        ("failed", "verified", False, [], "failed", "unconfirmed"),
        ("failed", "failed", False, [], "pending", "unconfirmed"),
        ("in-progress", "verified", False, [], "pending", "unconfirmed"),
        ("in-progress", "verified", True, [], "passed", "awaiting"),
        ("completed", "verified", False, ["report_confirmed"], "passed", "confirmed"),
        ("completed", "verified", False, [], "unknown", "unknown"),
        ("completed", "verified", False, ["report_confirmed", "workspace_resume"], "unknown", "unknown"),
        ("in-progress", "verified", False, ["report_rejected"], "unknown", "unconfirmed"),
        (
            "in-progress", "verified", False,
            ["awaiting_confirmation", "report_rejected"], "passed", "unconfirmed",
        ),
        (
            "in-progress", "verified", False,
            ["awaiting_confirmation", "workspace_resume", "workspace_resume", "report_rejected"],
            "passed", "unconfirmed",
        ),
        (
            "in-progress", "verified", False,
            ["awaiting_confirmation", "ticket_start", "workspace_resume", "report_rejected"],
            "unknown", "unconfirmed",
        ),
    ],
)
@pytest.mark.parametrize("timed", [True, False])
def test_workspace_delivery_across_status_outputs(
    cli: Runner, capsys, overall, last_ticket, awaiting, history, integration, confirmation, timed
) -> None:
    workspace = build_workspace(cli.project)
    tickets = {f"T{number:03}": {"status": "verified"} for number in range(1, 9)}
    tickets["T008"]["status"] = last_ticket
    extra = []
    for ticket_id in list(tickets)[1:]:
        path = f"tickets/{ticket_id}-login.md"
        (workspace / path).write_text(TICKET.replace("T001", ticket_id))
        extra.append(path)
    (workspace / "metadata/verification/tickets/F001.md").write_text(
        verification_text(workspace, "tickets", VERIFICATION_INPUTS["tickets"] + extra, feature="F001")
    )
    approvals = {**APPROVAL_ARTIFACTS, "tickets": APPROVAL_ARTIFACTS["tickets"] + extra}
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, approval_artifacts=approvals)
    )
    events = [{"type": kind, "timestamp": "2026-12-28T08:00:00Z"} for kind in history]
    if events and not timed:
        del events[-1]["timestamp"]
    _write_state(workspace, {
        "schema": 1,
        "status": overall,
        "tickets": tickets,
        "awaiting_confirmation": awaiting,
        "events": events,
    })
    before = {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    [item] = data["workspaces"]
    assert item["status"] == "done", item["attention"]
    summary = item["implementation"]
    assert summary["integration"] == integration
    assert summary["confirmation"] == confirmation
    assert item["execution"]["events"] == (events if timed else events[:-1])
    verified = 7 if last_ticket == "failed" else 8
    assert (summary["verified"], summary["total"]) == (verified, 8)
    assert [t["id"] for t in item["execution"]["failed"]] == (["T008"] if verified == 7 else [])
    assert cli.run("status") == 0
    text = capsys.readouterr().out
    assert "login: done" in text and f"verified={verified}/8" in text
    assert f"integration={integration} confirmation={confirmation}" in text
    for width in (50, 80):
        dashboard = render.plain_text(render.dashboard_lines(data, "login", width=width))
        assert "Planning done" in dashboard and f"{verified}/8 verified" in dashboard
        assert f"Integration {integration}" in dashboard and f"Report {confirmation}" in dashboard
    detail = render.plain_text(render.detail_lines(data, "login", width=80))
    assert f"Integration {integration}" in detail and f"Report {confirmation}" in detail
    _, steps = workflow.verify_sections(item)
    final, report, confirm = [step.status for step in steps]
    stage = workflow.stage_statuses(item)["verify"]
    if integration in ("failed", "unknown"):
        assert stage == final == "needs-attention"
        assert "verified" not in (report, confirm)
        wide = render.plain_text(render.dashboard_lines(data, "login", width=100))
        assert "! Final" in wide and "✓ Confirm" not in wide
    elif integration == "passed":
        assert final == report == "verified"
        if confirmation == "confirmed":
            assert stage == "approved" and confirm == "verified"
        elif confirmation == "awaiting":
            assert stage == confirm == "awaiting-approval"
        else:
            assert stage != "approved" and confirm == "pending"
    if integration == "failed":
        assert item["attention"]["kind"] == "integration"
        assert data["summary"]["attention"] == 1
        assert "attention: integration" in text and "! Integration failed" in dashboard
    else:
        assert (item["attention"] or {}).get("kind") != "integration"
    assert {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("bad_phase", ["invalid", None])
def test_bad_phase_keeps_other_verified_results(cli: Runner, capsys, bad_phase):
    workspace = build_workspace(cli.project)
    for n in range(2, 7):
        (workspace / f"tickets/T00{n}-extra.md").write_text(TICKET.replace("T001", f"T00{n}"))
    tickets = {f"T00{n}": {"status": "verified"} for n in range(1, 7)}
    tickets["T001"] = {"status": bad_phase}
    _write_state(workspace, {"status": "completed", "tickets": tickets})
    assert cli.run("status", "--json") == 0
    [item] = json.loads(capsys.readouterr().out)["workspaces"]
    assert item["implementation"]["verified"] == 5
    assert item["implementation"]["problems"]
    assert item["implementation"]["status"] == "unknown"
    assert [t["implementation"] for t in item["tickets"]] == ["unknown"] + ["verified"] * 5


def test_bad_verification_encoding_only_invalidates_affected_evidence(cli: Runner, capsys):
    workspace = build_workspace(cli.project)
    (workspace / "metadata/verification/specs/F001.md").write_bytes(b"\xff")
    _write_state(workspace, {"status": "completed", "tickets": {"T001": {"status": "verified"}}})
    assert cli.run("status", "--json") == 0
    [item] = json.loads(capsys.readouterr().out)["workspaces"]
    assert item["status"] == "invalid-done"
    assert item["implementation"]["verified"] == 1
    assert item["stages"][2]["verification"]["problems"]
    assert item["stages"][0]["status"] == "approved"


@pytest.mark.parametrize(("phase", "outcome"), [
    ("verified", "verification_failure"), ("failed", "verification_pass"),
])
def test_conflicting_result_never_counts_as_passed(cli: Runner, capsys, phase, outcome):
    workspace = build_workspace(cli.project)
    _write_state(workspace, {
        "status": "completed", "tickets": {"T001": {"status": phase}},
        "events": [{"type": outcome, "ticket": "T001", "timestamp": "2026-12-31T05:00:00Z"},
                   {"type": "report_confirmed", "timestamp": "2026-12-31T05:01:00Z"}],
    })
    assert cli.run("status", "--json") == 0
    [item] = json.loads(capsys.readouterr().out)["workspaces"]
    assert metrics.implementation_progress(item) == (0, 1)
    assert item["implementation"]["integration"] != "passed"
    assert item["tickets"][0]["implementation"] == "unknown"
    assert any("T001" in message for message in item["implementation"]["problems"])
    for stage in ("implement", "verify"):
        roles = workflow.stage_roles(item, stage)
        assert next(r for r in roles if r.label == "T001 验证者").status == "记录冲突"
