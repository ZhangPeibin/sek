from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sek.errors import SekError
from sek.tui import render, state
from sek.tui.state import Session

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def workspace(slug: str, status: str = "done", **extra) -> dict:
    data = {
        "slug": slug,
        "title": f"Requirement {slug}",
        "requirement": f"REQ-{slug}",
        "status": status,
        "current_stage": "done" if status == "done" else "tickets",
        "attention": None,
        "stages": [],
        "features": [],
        "tickets": [],
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(extra)
    return data


def payload(*workspaces: dict) -> dict:
    return {
        "schema": 1,
        "project": "/project",
        "summary": {
            "workspaces": len(workspaces),
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def text(lines: list[list[render.Span]]) -> str:
    return render.plain_text(lines)


class Loader:
    def __init__(self, data: dict | None = None, error: Exception | None = None) -> None:
        self.data = data
        self.error = error
        self.calls = 0
        self.projects: list[Path] = []

    def __call__(self, project: Path) -> dict:
        self.calls += 1
        self.projects.append(project)
        if self.error is not None:
            raise self.error
        assert self.data is not None
        return self.data


def test_action_mapping_and_navigation_helpers() -> None:
    assert state.action_for_key("j") == "down"
    assert state.action_for_key("k") == "up"
    assert state.action_for_key("g") == "toggle-flow"
    assert state.action_for_key("r") == "refresh"
    assert state.action_for_key("q") == "quit"
    assert state.action_for_key("ctrl-c") == "quit"
    assert state.action_for_key("1") == "area-portfolio"
    assert state.action_for_key("4") == "area-timeline"
    assert state.action_for_key("tab") == "next-area"
    assert state.action_for_key("shift-tab") == "prev-area"
    assert state.action_for_key("x") is None
    assert state.choose_slug([], "x") is None
    assert state.choose_slug(["a", "b"], "b") == "b"
    assert state.choose_slug(["a", "b"], "gone") == "a"
    assert state.move_slug([], None, 1) is None
    assert state.move_slug(["a", "b"], "a", 1) == "b"
    assert state.move_slug(["a", "b"], "a", -1) == "a"
    assert state.move_slug(["a", "b"], "b", 1) == "b"
    assert state.clamp_scroll(10, 5, 3) == 2
    assert state.clamp_scroll(-4, 5, 3) == 0


def test_session_selection_follows_time_sorted_workspace_order(tmp_path: Path) -> None:
    loader = Loader(
        payload(
            workspace("alpha", updated_at="2026-12-17T10:00:00Z"),
            workspace("beta", updated_at="2026-12-18T09:30:00Z"),
        )
    )
    session = Session(
        tmp_path / "project",
        loader,
        theme_loader=lambda: "tokyo_night_day",
    )
    assert session.selected_slug == "beta"
    session.move_vertical(1)
    assert session.selected_slug == "alpha"
    session.move_vertical(1)
    assert session.selected_slug == "alpha"
    session.move_vertical(-1)
    assert session.selected_slug == "beta"


def test_session_startup_theme_uses_saved_config_and_environment(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SEK_TUI_THEME", raising=False)
    monkeypatch.delenv("SEK_RULES_REPO", raising=False)
    monkeypatch.delenv("SEK_RULES_REF", raising=False)
    directory = home / ".sek"
    directory.mkdir()
    config_file = directory / "config.toml"
    config_file.write_text('theme = "dracula"\n', encoding="utf-8")
    project = tmp_path / "project"
    loader = Loader(payload(workspace("alpha")))
    assert Session(project, loader).theme == "dracula"

    monkeypatch.setenv("SEK_TUI_THEME", "nord")
    assert Session(project, loader).theme == "nord"

    monkeypatch.setenv("SEK_TUI_THEME", "unknown")
    assert Session(project, loader).theme == "sek_dark"

    monkeypatch.delenv("SEK_TUI_THEME")
    config_file.write_text('theme = "gone_theme"\n', encoding="utf-8")
    assert Session(project, loader).theme == "sek_dark"


def test_session_initial_load_selects_first_workspace(tmp_path: Path) -> None:
    project = tmp_path / "project"
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(project, loader)

    assert loader.calls == 1
    assert loader.projects == [project]
    assert session.selected_slug == "alpha"
    assert session.error is None
    assert session.selected_workspace()["slug"] == "alpha"


def test_session_refresh_keeps_selection_and_falls_back(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(tmp_path / "project", loader)
    session.move_selection(1)
    assert session.selected_slug == "beta"

    loader.data = payload(workspace("beta"), workspace("gamma"))
    assert session.refresh() is True
    assert loader.calls == 2
    assert session.selected_slug == "beta"

    loader.data = payload(workspace("gamma"))
    assert session.refresh() is True
    assert session.selected_slug == "gamma"

    loader.data = payload()
    assert session.refresh() is True
    assert session.selected_slug is None

    loader.data = payload(workspace("delta"))
    assert session.refresh() is True
    assert session.selected_slug == "delta"


def test_session_navigation_and_scroll(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(tmp_path / "project", loader)
    assert session.active_area == "dashboard"
    session.scroll_by(1, 4)
    assert session.scroll == 4
    assert session.active_scroll() == 4
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.scroll == 0
    session.scroll_by(1, 4)
    assert session.scroll == 4
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.scroll == 4
    session.move_selection(-1)
    assert session.selected_slug == "alpha"
    assert session.scroll == 0
    session.scroll_by(1, 100)
    session.clamp_scroll(5, 8)
    assert session.scroll == 3


def test_session_area_focus_flow_toggle_refresh_and_scroll_kept(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(tmp_path / "project", loader)
    assert session.active_area == "dashboard"
    session.set_area("run")
    assert session.active_area == "run"
    session.toggle_flow()
    assert session.active_area == "flow"
    session.toggle_flow()
    assert session.active_area == "run"
    session.set_area("timeline")
    session.toggle_flow()
    assert session.active_area == "flow"
    session.toggle_flow()
    assert session.active_area == "timeline"
    session.scroll = 4
    session.set_area("unknown")
    assert session.active_area == "timeline"
    assert session.scroll == 4

    loader.data = payload(workspace("alpha", status="done"), workspace("beta"))
    assert session.refresh() is True
    assert session.active_area == "timeline"
    assert session.selected_slug == "alpha"
    assert session.scroll == 4
    assert session.error is None
    assert session.loaded_at is not None

    session.set_area("flow")
    assert session.previous_area == "timeline"
    assert session.scroll == 0
    session.set_area("flow")
    assert session.previous_area == "timeline"
    session.toggle_flow()
    assert session.active_area == "timeline"

    session.scroll = 12
    assert session.run_command("overview") is True
    assert session.active_area == "portfolio"
    assert session.scroll == 0


def test_session_flow_toggle_restores_each_main_view_and_defaults_plan(
    tmp_path: Path,
) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path / "project", lambda project: data)
    for area in ("portfolio", "run", "plan", "timeline"):
        session.set_area(area)
        session.scroll = 5
        session.toggle_flow()
        assert session.active_area == "flow"
        assert session.previous_area == area
        assert session.scroll == 0
        session.scroll_by(1, 3)
        assert session.active_scroll() == 3
        session.toggle_flow()
        assert session.active_area == area
        assert session.scroll == 0

    session.active_area = "flow"
    session.previous_area = None
    session.scroll = 4
    session.toggle_flow()
    assert session.active_area == "plan"
    assert session.scroll == 0

    session.active_area = "flow"
    session.previous_area = "missing"
    session.toggle_flow()
    assert session.active_area == "plan"


def test_session_flow_follows_workspace_selection_and_resets_scroll(
    tmp_path: Path,
) -> None:
    def item(ticket_id: str, title: str) -> dict:
        return {
            "id": ticket_id,
            "title": title,
            "status": "pending",
            "blocked_by": [],
            "acceptance": {"checked": 0, "total": 1},
        }

    alpha = workspace(
        "alpha",
        tickets=[item("T001", "Alpha ticket")],
        updated_at="2026-12-20T10:00:00Z",
    )
    beta = workspace(
        "beta",
        tickets=[item("T009", "Beta ticket")],
        updated_at="2026-12-19T10:00:00Z",
    )
    loader = Loader(payload(alpha, beta))
    session = Session(tmp_path / "project", loader)
    session.set_area("flow")
    session.scroll_by(1, 7)
    assert session.scroll > 0
    body = text(render.view_body_lines(
        session.visible_data(), session.selected_slug, area="flow", width=80
    ))
    assert "T001" in body and "T009" not in body

    session.move_vertical(1)
    assert session.active_area == "flow"
    assert session.selected_slug == "beta"
    assert session.scroll == 0
    body = text(render.view_body_lines(
        session.visible_data(), session.selected_slug, area="flow", width=80
    ))
    assert "T009" in body and "T001" not in body

    updated = workspace(
        "beta",
        tickets=[item("T010", "Updated beta ticket")],
        updated_at="2026-12-19T10:00:00Z",
    )
    loader.data = payload(alpha, updated)
    assert session.refresh(now=NOW) is True
    assert session.active_area == "flow"
    assert session.selected_slug == "beta"
    body = text(render.view_body_lines(
        session.visible_data(), session.selected_slug, area="flow", width=80
    ))
    assert "T010" in body
    assert "T009" not in body


def test_session_enter_in_flow_leaves_view_unchanged(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path / "project", lambda project: data)
    session.set_area("flow")
    session.scroll = 3
    session.open_selection()
    assert session.active_area == "flow"
    assert session.previous_area == "dashboard"
    assert session.scroll == 3


def test_session_active_area_routes_per_area_movement_keys(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path / "project", Loader(data))
    assert session.active_area == "dashboard"
    session.move_vertical(1)
    assert session.selected_slug == "beta"
    session.move_horizontal(1)
    assert session.selected_slug == "beta"

    session.set_area("timeline")
    session.move_vertical(-1)
    assert session.selected_slug == "alpha"
    session.move_horizontal(-1)
    assert session.selected_slug == "alpha"

    session.set_area("flow")
    session.move_vertical(1)
    assert session.selected_slug == "beta"
    session.move_horizontal(1)
    assert session.selected_slug == "beta"

    session.set_area("run")
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)
    assert session.selected_slug == "beta"


def test_session_area_commands_and_overview_top(tmp_path: Path) -> None:
    data = payload(workspace("alpha"))
    session = Session(tmp_path / "project", Loader(data))
    for command, expected in (
        ("portfolio", "portfolio"),
        ("overview", "portfolio"),
        ("dashboard", "dashboard"),
        ("home", "dashboard"),
        ("run", "run"),
        ("plan", "plan"),
        ("workspaces", "plan"),
        ("workspace", "plan"),
        ("tracking", "plan"),
        ("timeline", "timeline"),
    ):
        session.set_area("portfolio" if expected != "portfolio" else "run")
        session.scroll = 30
        assert session.run_command(command) is True
        assert session.active_area == expected
        assert session.scroll == 0
    session.set_area("plan")
    for removed in ("board", "kanban", "flow", "graph"):
        assert session.run_command(removed) is False
        assert session.active_area == "plan"
        assert "unknown command" in session.notice


def test_chrome_and_view_row_math() -> None:
    assert render.main_height(10) == 4
    assert render.view_rows(10) == 7
    assert render.view_rows(4, "dashboard") == 4
    assert render.chrome_rows(2) == 0


def test_session_refresh_error_keeps_data_and_recovers(tmp_path: Path, caplog) -> None:
    project = tmp_path / "project"
    loader = Loader(payload(workspace("alpha")))
    session = Session(project, loader)
    original = session.data

    loader.error = SekError(1, "status unavailable")
    with caplog.at_level(logging.ERROR, logger="sek.tui.state"):
        assert session.refresh() is False
    assert session.error == "status unavailable"
    assert session.data is original
    assert session.selected_slug == "alpha"
    assert "failed to load planning status" in caplog.text
    assert any(record.exc_info for record in caplog.records)

    loader.error = None
    loader.data = payload(workspace("alpha", status="done"))
    assert session.refresh() is True
    assert session.error is None
    assert session.selected_slug == "alpha"


def test_session_initial_error_stays_empty_and_refresh_recovers(tmp_path: Path, caplog) -> None:
    loader = Loader(error=SekError(1, "missing script"))
    with caplog.at_level(logging.ERROR, logger="sek.tui.state"):
        session = Session(tmp_path / "project", loader)

    assert session.error == "status unavailable"
    assert session.data["workspaces"] == []
    assert session.selected_slug is None
    assert caplog.records

    loader.error = None
    loader.data = payload(workspace("alpha"))
    assert session.refresh() is True
    assert session.error is None
    assert session.selected_slug == "alpha"


def test_session_rejects_invalid_status_data(tmp_path: Path, caplog) -> None:
    loader = Loader(data={"schema": 1})
    with caplog.at_level(logging.ERROR, logger="sek.tui.state"):
        session = Session(tmp_path / "project", loader)
    assert "invalid status data" in session.error
    assert session.data["workspaces"] == []
    assert caplog.records


def active_workspace(slug: str = "alpha", **extra) -> dict:
    return workspace(
        slug,
        status="in-progress",
        implementation={
            "status": "in-progress",
            "verified": 0,
            "total": 1,
            "problems": [],
            "awaiting_confirmation": False,
        },
        tickets=[
            {
                "id": "T001",
                "title": "Ticket T001",
                "status": "pending",
                "implementation": "in-progress",
                "implementation_updated_at": "2026-12-22T11:55:00Z",
            }
        ],
        **extra,
    )


def test_active_execution_detection_covers_summary_tickets_and_legacy_data() -> None:
    from sek.tui import metrics

    impl_active = workspace(
        "impl",
        status="in-progress",
        implementation={"status": "in-progress", "verified": 0, "total": 1},
    )
    assert metrics.has_active_execution(payload(impl_active)) is True

    ticket_active = workspace(
        "ticket",
        status="in-progress",
        implementation={"status": "completed", "verified": 1, "total": 2},
        tickets=[
            {
                "id": "T001",
                "status": "pending",
                "implementation": "verifying",
            }
        ],
    )
    assert metrics.has_active_execution(payload(ticket_active)) is True

    summary_active = workspace(
        "summary",
        status="in-progress",
        implementation={"status": "completed", "verified": 1, "total": 1},
        execution={
            "developing": [{"id": "T002", "phase": "in-progress", "attempts": 1}],
            "verifying": [],
        },
    )
    assert metrics.has_active_execution(payload(summary_active)) is True

    idle_planning = workspace(
        "planning",
        status="in-progress",
        tickets=[{"id": "T001", "status": "pending"}],
    )
    assert metrics.has_active_execution(payload(idle_planning)) is False
    malformed = workspace(
        "malformed",
        status="in-progress",
        implementation={"status": "unknown", "verified": 0, "total": 1},
        tickets=7,
        execution="invalid",
    )
    assert metrics.has_active_execution(payload(malformed)) is False


def test_session_tick_polls_active_execution_every_two_seconds(tmp_path: Path) -> None:
    loader = Loader(payload(active_workspace()))
    session = Session(tmp_path / "project", loader)
    assert session.is_active() is True
    assert loader.calls == 1

    start = NOW
    assert session.tick(start) is False
    assert loader.calls == 1
    delay = session.poll_delay(start)
    assert delay is not None and abs(delay - 2.0) < 1e-6
    assert session.tick(start + timedelta(seconds=1, milliseconds=999)) is False
    assert loader.calls == 1

    assert session.tick(start + timedelta(seconds=2)) is True
    assert loader.calls == 2
    assert session.loaded_at == start + timedelta(seconds=2)
    assert session.tick(start + timedelta(seconds=3)) is False
    assert loader.calls == 2
    assert session.tick(start + timedelta(seconds=4)) is True
    assert loader.calls == 3
    assert session.loaded_at == start + timedelta(seconds=4)


def test_session_idle_does_not_auto_poll_but_manual_refresh_reloads(
    tmp_path: Path,
) -> None:
    idle = workspace("alpha", status="done")
    loader = Loader(payload(idle))
    session = Session(tmp_path / "project", loader)
    assert session.is_active() is False
    assert loader.calls == 1

    start = NOW
    assert session.tick(start) is False
    assert session.tick(start + timedelta(seconds=2)) is False
    assert session.tick(start + timedelta(seconds=20)) is False
    assert loader.calls == 1
    assert session.poll_delay(start) is None

    loader.data = payload(workspace("alpha", status="done"))
    assert session.refresh(now=start) is True
    assert loader.calls == 2
    assert session.loaded_at == start


def test_session_auto_polling_stops_after_active_work_finishes(tmp_path: Path) -> None:
    loader = Loader(payload(active_workspace()))
    session = Session(tmp_path / "project", loader)
    start = NOW
    session.tick(start)
    loader.data = payload(workspace("alpha", status="done"))
    assert session.tick(start + timedelta(seconds=2)) is True
    assert loader.calls == 2
    assert session.is_active() is False
    assert session.poll_delay(start + timedelta(seconds=2)) is None
    assert session.tick(start + timedelta(seconds=4)) is False
    assert session.tick(start + timedelta(seconds=10)) is False
    assert loader.calls == 2


def test_session_refresh_preserves_view_filter_selection_scroll_and_board(
    tmp_path: Path,
) -> None:
    def workspace_with_phases(slug: str, updated_at: str, phases: list[str]) -> dict:
        return workspace(
            slug,
            status="in-progress",
            updated_at=updated_at,
            implementation={
                "status": "in-progress",
                "verified": 0,
                "total": len(phases),
                "problems": [],
                "awaiting_confirmation": False,
            },
            tickets=[
                {
                    "id": f"T{index:03d}",
                    "title": f"Ticket {index}",
                    "status": "pending",
                    "implementation": phase,
                }
                for index, phase in enumerate(phases, start=1)
            ],
        )

    beta = workspace_with_phases(
        "beta", "2026-12-22T11:00:00Z", ["in-progress", "in-progress"]
    )
    alpha = workspace_with_phases("alpha", "2026-12-22T10:00:00Z", ["pending"])
    loader = Loader(payload(beta, alpha))
    session = Session(tmp_path / "project", loader)
    assert session.selected_slug == "beta"

    session.start_filter()
    session.input_text = "a"
    session.submit_input()
    assert session.filter == "a"
    session.set_area("run")
    session.move_vertical(1)
    assert session.board_selection() == (0, 1)
    session.scroll = 5

    loader.data = payload(
        workspace_with_phases(
            "beta", "2026-12-22T11:00:00Z", ["in-progress", "verified"]
        ),
        alpha,
    )
    assert session.tick(NOW) is False
    assert session.tick(NOW + timedelta(seconds=2)) is True
    assert session.active_area == "run"
    assert session.filter == "a"
    assert session.selected_slug == "beta"
    assert session.scroll == 5
    assert session.board_selection() == (0, 0)

    session.scroll = 50
    session.clamp_scroll(5, 3)
    assert session.scroll == 0

    loader.data = payload(workspace_with_phases("alpha", "2026-12-22T10:00:00Z", ["pending"]))
    assert session.refresh(now=NOW) is True
    assert session.active_area == "run"
    assert session.filter == "a"
    assert session.selected_slug == "alpha"
    assert session.scroll == 0
    assert session.board_selection() == (0, 0)


def timeline_workspace(
    slug: str,
    events: list[dict],
    *,
    updated_at: str = "2026-12-22T11:00:00Z",
) -> dict:
    return active_workspace(
        slug,
        title=f"{slug.title()} requirement",
        updated_at=updated_at,
        execution={"events": events},
    )


def test_session_timeline_filter_scroll_selection_and_enter(tmp_path: Path) -> None:
    from sek.tui import render

    alpha_events = [
        {
            "type": "ticket_start",
            "timestamp": f"2026-12-22T09:{minute:02d}:00Z",
            "ticket": "T001",
            "note": f"alpha-marker-{minute}",
        }
        for minute in range(10)
    ]
    beta_events = [
        {
            "type": "verification_pass",
            "timestamp": "2026-12-22T10:00:00Z",
            "ticket": "T002",
            "note": "beta-marker",
        }
    ]
    alpha = timeline_workspace(
        "alpha", alpha_events, updated_at="2026-12-22T09:00:00Z"
    )
    beta = timeline_workspace(
        "beta", beta_events, updated_at="2026-12-22T12:00:00Z"
    )
    session = Session(tmp_path / "project", Loader(payload(alpha, beta)))
    assert session.selected_slug == "beta"
    session.set_area("timeline")

    def screen(scroll: int, *, height: int = 22, width: int = 80) -> str:
        return render.plain_text(
            render.render_screen(
                session.visible_data(),
                project="/tmp/project",
                selected_slug=session.selected_slug,
                scroll=scroll,
                width=width,
                height=height,
                active_area=session.active_area,
                filter_text=session.filter,
                loaded_at=session.loaded_at,
                now=NOW,
            )
        )

    top = screen(0)
    session.scroll_by(1, 8)
    assert session.scroll == 8
    session.clamp_scroll(5, 12)
    assert session.scroll == 7
    scrolled = screen(session.scroll)
    assert scrolled != top
    assert "alpha-marker-9" in top and "alpha-marker-0" not in top
    assert "alpha-marker-0" in scrolled and "alpha-marker-9" not in scrolled

    session.move_vertical(1)
    assert session.active_area == "timeline"
    assert session.selected_slug == "alpha"
    assert session.scroll == 0
    session.open_selection()
    assert session.active_area == "plan"
    assert session.selected_slug == "alpha"

    session.set_area("timeline")
    session.start_filter()
    session.input_text = "beta"
    session.submit_input()
    filtered = text(
        render.view_body_lines(
            session.visible_data(), "beta", area="timeline", width=80, now=NOW
        )
    )
    assert "beta-marker" in filtered
    assert "alpha-marker" not in filtered
    session.start_filter()
    session.input_text = "zzz"
    session.submit_input()
    no_match = text(
        render.view_body_lines(
            session.visible_data(), None, area="timeline", width=80, now=NOW
        )
    )
    assert "No execution events recorded." in no_match
    session.clear_filter()
    assert session.selected_slug is not None


def test_session_timeline_auto_refresh_appends_events_without_losing_state(
    tmp_path: Path,
) -> None:
    from sek.tui import render

    first = timeline_workspace(
        "alpha",
        [
            {
                "type": "workspace_start",
                "timestamp": "2026-12-22T09:00:00Z",
                "note": "original-marker",
            }
        ],
        updated_at="2026-12-22T09:00:00Z",
    )
    second = timeline_workspace(
        "beta",
        [
            {
                "type": "ticket_start",
                "timestamp": "2026-12-22T09:30:00Z",
                "ticket": "T009",
                "note": "second-marker",
            }
        ],
        updated_at="2026-12-22T10:00:00Z",
    )
    loader = Loader(payload(first, second))
    session = Session(tmp_path / "project", loader)
    start = NOW
    assert session.selected_slug == "beta"
    session.set_area("timeline")
    session.start_filter()
    session.input_text = "a"
    session.submit_input()
    session.scroll_by(1, 2)
    assert session.scroll == 2
    assert session.tick(start) is False

    updated_alpha = timeline_workspace(
        "alpha",
        [
            *first["execution"]["events"],
            {
                "type": "verification_pass",
                "timestamp": "2026-12-22T11:55:00Z",
                "ticket": "T001",
                "commit": "fresh123456",
                "note": "fresh-marker",
            },
        ],
        updated_at="2026-12-22T09:00:00Z",
    )
    loader.data = payload(updated_alpha, second)
    assert session.tick(start + timedelta(seconds=2)) is True
    assert session.active_area == "timeline"
    assert session.filter == "a"
    assert session.selected_slug == "beta"
    assert session.scroll == 2

    def timeline_text() -> str:
        return render.plain_text(
            render.view_body_lines(
                session.visible_data(),
                session.selected_slug,
                area="timeline",
                width=120,
                now=start + timedelta(seconds=2),
            )
        )

    rendered = timeline_text()
    assert "fresh-marker" in rendered
    assert "fresh123456" in rendered
    assert "original-marker" in rendered
    assert "second-marker" in rendered
    assert rendered.count("fresh-marker") == 1
    assert rendered.count("original-marker") == 1
    assert rendered.count("second-marker") == 1
    assert rendered.index("fresh-marker") < rendered.index("second-marker")
    assert rendered.index("second-marker") < rendered.index("original-marker")

    assert session.refresh(now=start + timedelta(seconds=3)) is True
    again = timeline_text()
    assert again == rendered
    assert again.count("fresh-marker") == 1


def test_session_refresh_failure_retains_data_and_recovers_on_a_later_tick(
    tmp_path: Path, caplog
) -> None:
    loader = Loader(payload(active_workspace()))
    session = Session(tmp_path / "project", loader)
    start = NOW
    session.tick(start)
    original = session.data
    loaded_before = session.loaded_at
    session.set_area("timeline")
    session.scroll = 4
    session.start_filter()
    session.input_text = "alpha"
    session.submit_input()

    loader.error = SekError(1, "status unavailable")
    with caplog.at_level(logging.ERROR, logger="sek.tui.state"):
        assert session.tick(start + timedelta(seconds=2)) is False
    assert loader.calls == 2
    assert session.error == "status unavailable"
    assert session.data is original
    assert session.loaded_at == loaded_before
    assert session.active_area == "timeline"
    assert session.filter == "alpha"
    assert session.selected_slug == "alpha"
    assert session.scroll == 4
    assert session.tick(start + timedelta(seconds=3)) is False
    assert loader.calls == 2

    loader.error = None
    restored = payload(workspace("alpha", status="done"))
    loader.data = restored
    assert session.tick(start + timedelta(seconds=4)) is True
    assert loader.calls == 3
    assert session.error is None
    assert session.data is restored
    assert session.loaded_at == start + timedelta(seconds=4)
    assert session.active_area == "timeline"
    assert session.filter == "alpha"
    assert session.selected_slug == "alpha"
    assert session.scroll == 4


def test_loader_details_are_discarded(tmp_path: Path, caplog) -> None:
    session = Session(tmp_path, Loader(error=RuntimeError("token=example-private")))
    assert session.error and "example-private" not in session.error
    assert "example-private" not in caplog.text
