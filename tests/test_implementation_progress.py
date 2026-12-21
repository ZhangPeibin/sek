from __future__ import annotations

import json
import sys
from pathlib import Path

from conftest import Runner
from test_task_definition_checks import build_workspace

ROOT = Path(__file__).resolve().parents[1]
TASK_SCRIPTS = ROOT / "skills" / "task-definition" / "scripts"
if str(TASK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(TASK_SCRIPTS))

import workspace_status  # noqa: E402
from sek import status  # noqa: E402
from sek.tui import render  # noqa: E402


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
    assert "impl: verified" in board

    left = render.plain_text(
        render.left_column_lines(
            data,
            "/tmp/project",
            "login",
            width=44,
            height=30,
            active=True,
        )
    )
    assert "Implementation" in left
    assert "in-progress" in left
    assert "1/1 verified" in left


def test_tui_missing_and_malformed_state_and_sanitization(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    _write_state(workspace, "{bad")
    data = _status_data(workspace)
    detail = render.plain_text(render.detail_lines(data, "login", width=80))
    assert "unavailable/problem" in detail
    assert "impl: unknown" in detail
    board = render.plain_text(render.board_lines(data, "login", width=90))
    assert "impl: unknown" in board
    left = render.plain_text(
        render.left_column_lines(
            data,
            "/tmp/project",
            "login",
            width=40,
            height=30,
        )
    )
    assert "unavailable/problem" in left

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
