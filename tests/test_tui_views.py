from __future__ import annotations

from pathlib import Path

from sek.tui import app, metrics, render, state
from sek.tui.state import Session


def ticket(
    ticket_id: str,
    *,
    status: str = "pending",
    title: str = "Ticket title",
    blocked_by: list[str] | None = None,
    checked: int = 0,
    total: int = 2,
    issue: int | None = None,
) -> dict:
    return {
        "id": ticket_id,
        "title": title,
        "feature": "F001",
        "status": status,
        "blocked_by": list(blocked_by or []),
        "acceptance": {"checked": checked, "total": total},
        "issue": issue,
    }


def stage(stage_id: str, status: str) -> dict:
    return {"id": stage_id, "status": status}


def workspace(slug: str = "alpha", **overrides) -> dict:
    data = {
        "slug": slug,
        "title": "Alpha requirement",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": [
            stage("requirement", "approved"),
            stage("code-plan", "verified"),
            stage("specs", "verified"),
            stage("tickets", "awaiting-approval"),
            stage("final-check", "pending"),
        ],
        "features": [
            {
                "id": "F001",
                "title": "Alpha feature",
                "spec_ready": True,
                "tickets": ["T001", "T002", "T003"],
            }
        ],
        "tickets": [
            ticket("T001", status="done", title="First done ticket", checked=2, total=2),
            ticket(
                "T002",
                status="in-progress",
                title="Work in progress ticket",
                blocked_by=["T001"],
                checked=1,
                total=4,
            ),
            ticket("T003", status="pending", title="Waiting ticket", checked=0, total=3),
        ],
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(overrides)
    return data


def payload(*workspaces: dict) -> dict:
    tickets_total = sum(len(item.get("tickets") or []) for item in workspaces)
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": len(workspaces),
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": len(workspaces), "invalid": 0},
            "attention": sum(1 for item in workspaces if item.get("attention")),
            "features": sum(len(item.get("features") or []) for item in workspaces),
            "tickets": tickets_total,
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def text(lines: list[list[render.Span]]) -> str:
    return render.plain_text(lines)


def test_metrics_stage_and_overall_progress() -> None:
    ws = workspace()
    assert metrics.stage_counts(ws) == (3, 5)
    assert metrics.workspace_percent(ws) == 60
    assert metrics.overall_percent(payload(ws)) == 60
    done = workspace(status="done", stages=[])
    assert metrics.workspace_percent(done) == 100
    assert metrics.overall_percent(payload()) == 0
    assert metrics.overall_percent({}) == 0


def test_metrics_ticket_counts_acceptance_and_columns() -> None:
    ws = workspace()
    assert metrics.ticket_counts(ws) == {"total": 3, "pending": 1, "in-progress": 1, "done": 1}
    assert metrics.acceptance_percent(ws["tickets"][1]) == 25
    assert metrics.acceptance_percent({"acceptance": {"checked": 5, "total": 2}}) == 100
    assert metrics.acceptance_percent({"acceptance": None}) is None
    assert metrics.acceptance_percent({"acceptance": {"checked": 0, "total": 0}}) is None
    columns = metrics.ticket_columns(
        workspace(
            tickets=[
                ticket("T001", status="done"),
                ticket("T002", status="blocked"),
                ticket("T003", status="done"),
            ]
        )
    )
    assert [(status, len(items)) for status, _, items in columns] == [
        ("pending", 0),
        ("in-progress", 0),
        ("done", 2),
        ("blocked", 1),
    ]


def test_metrics_features_with_progress() -> None:
    features = metrics.features_with_progress(workspace())
    assert features == [
        {
            "id": "F001",
            "title": "Alpha feature",
            "spec_ready": True,
            "done": 1,
            "total": 3,
        }
    ]


def test_overview_renders_progress_attention_and_features() -> None:
    ws = workspace(
        attention={
            "kind": "approval",
            "stage": "tickets",
            "message": "Plan is ready for approval",
        }
    )
    second = workspace("beta", title="Beta requirement", stages=[stage("requirement", "pending")])
    data = payload(ws, second)
    lines = render.overview_lines(data, "alpha", width=120)
    rendered = text(lines)
    assert "Project progress" in rendered
    assert "Workspace / Title" in rendered
    assert "alpha" in rendered
    assert "Alpha requirement" in rendered
    assert "60%" in rendered
    assert "1/3" in rendered
    assert "attention" in rendered or "Attention" in rendered
    assert "Plan is ready for approval" in rendered
    assert "Features" in rendered
    assert "F001" in rendered
    assert "Alpha feature" in rendered
    assert "[spec ready]" in rendered
    selected = [line for line in lines if any(span.style == "selected" for span in line)]
    assert selected
    assert all(span.style in {"selected", "accent"} or span.style in {
        "green", "blue", "yellow", "red", "gray", "border"
    } for line in selected for span in line)


def test_overview_narrow_and_empty_states() -> None:
    data = payload(workspace())
    narrow = text(render.overview_lines(data, "alpha", width=70))
    assert "alpha" in narrow
    assert "3/5 stages" in narrow
    assert "Features" in narrow

    empty = text(render.overview_lines(payload(), None, width=80))
    assert "No planning workspaces in this project." in empty


def test_board_renders_columns_cards_and_progress() -> None:
    data = payload(workspace())
    lines = render.board_lines(data, "alpha", width=120)
    rendered = text(lines)
    assert "Board" in rendered
    assert "Pending  1" in rendered
    assert "In Progress  1" in rendered
    assert "Done  1" in rendered
    for expected in (
        "T001",
        "First done ticket",
        "T002",
        "Work in progress ticket",
        "T003",
        "Waiting ticket",
        "F001",
        "blocked by T001",
        "1/4",
    ):
        assert expected in rendered
    assert all(render.display_width("".join(span.text for span in line)) <= 120 for line in lines)
    assert any(span.style == "pill_gray" for line in lines for span in line)
    assert any(span.style == "pill_blue" for line in lines for span in line)
    assert any(span.style == "pill_green" for line in lines for span in line)
    assert any("█" in span.text for line in lines for span in line)


def test_board_narrow_empty_and_missing_workspace() -> None:
    data = payload(workspace())
    narrow = text(render.board_lines(data, "alpha", width=60))
    assert "T001" in narrow and "T003" in narrow
    empty_ws = workspace(tickets=[], features=[])
    empty = text(render.board_lines(payload(empty_ws), "alpha", width=80))
    assert "No tickets in this workspace." in empty
    missing = text(render.board_lines(data, "missing", width=80))
    assert "Select a workspace." in missing
    no_ws = text(render.board_lines(payload(), None, width=80))
    assert "No planning workspaces in this project." in no_ws


def test_timeline_renders_stage_rail_and_selection() -> None:
    first = workspace()
    second = workspace("beta", title="Beta requirement")
    data = payload(first, second)
    lines = render.timeline_lines(data, "beta", width=120)
    rendered = text(lines)
    assert "Timeline" in rendered
    assert "approved/verified" in rendered
    assert "alpha" in rendered
    assert "beta" in rendered
    assert "✓" in rendered and "◐" in rendered and "○" in rendered
    assert "60%" in rendered
    assert "1/3" in rendered
    selected = [line for line in lines if any(span.style == "selected" for span in line)]
    assert selected
    assert any("beta" in "".join(span.text for span in line) for line in selected)


def test_timeline_narrow_and_empty() -> None:
    data = payload(workspace())
    narrow = text(render.timeline_lines(data, "alpha", width=70))
    assert "alpha" in narrow
    assert "Alpha requirement" in narrow
    assert "60%" in narrow
    empty = text(render.timeline_lines(payload(), None, width=80))
    assert "No planning workspaces in this project." in empty


def test_tabs_and_footer_highlight_active_view() -> None:
    lines = render.tabs_line("board")
    rendered = "".join(span.text for span in lines)
    for label in ("1 Overview", "2 Workspaces", "3 Board", "4 Timeline", "5 Flow"):
        assert label in rendered
    active = [span.text for span in lines if span.style == "tab_active"]
    assert active == ["3 Board"]
    assert "g flow" in render.plain_text([render.footer_line("tracking")])
    assert "g tracking" in render.plain_text([render.footer_line("graph")])
    assert "1-5 views" in render.plain_text([render.footer_line("overview")])


def test_render_screen_switches_full_width_views() -> None:
    data = payload(
        workspace(
            attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"}
        )
    )
    overview = text(
        render.render_screen(
            data, project="/tmp/project", selected_slug="alpha", width=120, height=30, view="overview"
        )
    )
    board = text(
        render.render_screen(
            data, project="/tmp/project", selected_slug="alpha", width=120, height=30, view="board"
        )
    )
    timeline = text(
        render.render_screen(
            data, project="/tmp/project", selected_slug="alpha", width=120, height=30, view="timeline"
        )
    )
    assert "Project progress" in overview
    assert "Features" in overview
    assert "Board" in board
    assert "Timeline" in timeline
    assert "Workspaces" in overview.splitlines()[2]


def test_wrap_display_breaks_on_words_and_truncates() -> None:
    assert render.wrap_display("Open the status window", 12, max_lines=2) == [
        "Open the",
        "status…",
    ]
    assert render.wrap_display("short", 10) == ["short"]
    assert render.wrap_display("", 10) == [""]
    wrapped = render.wrap_display("Supercalifragilistic", 8, max_lines=2)
    assert len(wrapped) == 2
    assert render.display_width(wrapped[0]) <= 8
    assert wrapped[1].endswith("…")


def test_state_supports_multiple_views_and_view_keys() -> None:
    assert state.action_for_key("1") == "view-overview"
    assert state.action_for_key("3") == "view-board"
    assert state.action_for_key("4") == "view-timeline"
    assert state.action_for_key("tab") == "next-view"
    assert state.action_for_key("shift-tab") == "prev-view"
    assert state.VIEWS == ("overview", "tracking", "board", "timeline", "graph")
    assert app._map_key(ord("3")) == "view-board"
    assert app._map_key(ord("5")) == "view-graph"
    assert app._map_key(9) == "next-view"


def test_session_cycles_views_and_keeps_per_view_scroll(tmp_path: Path) -> None:
    data = payload(workspace())
    session = Session(tmp_path / "project", lambda project: data)
    assert session.view == "overview"
    session.scroll_by(1, 5)
    assert session.active_scroll() == 5
    session.cycle_view(1)
    assert session.view == "tracking"
    assert session.active_scroll() == 0
    session.scroll_by(1, 2)
    assert session.scroll == 2
    session.set_view("board")
    session.scroll_by(1, 3)
    assert session.view_scrolls["board"] == 3
    session.set_view("overview")
    assert session.active_scroll() == 5
    session.set_view("unknown")
    assert session.view == "overview"
    session.move_selection(0)
    session.reset_scrolls()
    assert session.active_scroll() == 0
