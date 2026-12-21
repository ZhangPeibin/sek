from __future__ import annotations

import logging
from pathlib import Path

from sek.errors import SekError
from sek.tui import state
from sek.tui.state import Session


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
    assert state.action_for_key("1") == "area-workspaces"
    assert state.action_for_key("4") == "area-flow"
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
    assert Session(project, loader).theme == "tokyo_night_day"

    monkeypatch.delenv("SEK_TUI_THEME")
    config_file.write_text('theme = "gone_theme"\n', encoding="utf-8")
    assert Session(project, loader).theme == "tokyo_night_day"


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
    assert session.active_area == "workspaces"
    session.scroll_by(1, 4)
    assert session.scroll == 4
    assert session.active_scroll() == 4
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.scroll == 4
    session.move_selection(1)
    assert session.selected_slug == "beta"
    session.move_selection(-1)
    assert session.selected_slug == "alpha"
    assert session.scroll == 4
    session.scroll_by(-1, 4)
    assert session.scroll == 0
    session.scroll_by(1, 100)
    session.clamp_scroll(5, 8)
    assert session.scroll == 3


def test_session_area_focus_flow_toggle_refresh_and_scroll_kept(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(tmp_path / "project", loader)
    assert session.active_area == "workspaces"
    session.set_area("board")
    assert session.active_area == "board"
    session.toggle_flow()
    assert session.active_area == "flow"
    session.toggle_flow()
    assert session.active_area == "board"
    session.set_area("timeline")
    session.toggle_flow()
    assert session.active_area == "flow"
    session.toggle_flow()
    assert session.active_area == "timeline"
    session.scroll = 4
    session.set_area("unknown")
    assert session.active_area == "timeline"

    loader.data = payload(workspace("alpha", status="done"), workspace("beta"))
    assert session.refresh() is True
    assert session.active_area == "timeline"
    assert session.selected_slug == "alpha"
    assert session.scroll == 4
    assert session.error is None

    session.set_area("flow")
    assert session.previous_area == "timeline"
    session.set_area("flow")
    assert session.previous_area == "timeline"
    session.toggle_flow()
    assert session.active_area == "timeline"

    session.scroll = 12
    assert session.run_command("overview") is True
    assert session.active_area == "timeline"
    assert session.scroll == 0
    assert session.pending_reveal is None


def test_session_active_area_routes_per_area_movement_keys(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path / "project", Loader(data))
    assert session.active_area == "workspaces"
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

    session.set_area("board")
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)
    assert session.selected_slug == "beta"


def test_session_area_commands_and_overview_top(tmp_path: Path) -> None:
    data = payload(workspace("alpha"))
    session = Session(tmp_path / "project", Loader(data))
    for command, expected in (
        ("workspaces", "workspaces"),
        ("workspace", "workspaces"),
        ("tracking", "workspaces"),
        ("board", "board"),
        ("kanban", "board"),
        ("timeline", "timeline"),
        ("flow", "flow"),
        ("graph", "flow"),
    ):
        session.scroll = 30
        assert session.run_command(command) is True
        assert session.active_area == expected
        assert session.pending_reveal == expected
        assert session.scroll == 30
    session.scroll = 30
    assert session.run_command("overview") is True
    assert session.active_area == "flow"
    assert session.scroll == 0
    assert session.pending_reveal is None
    session.scroll = 30
    assert session.run_command("dashboard") is True
    assert session.active_area == "flow"
    assert session.scroll == 0


def test_session_reveal_pending_scrolls_focused_area_into_view(tmp_path: Path) -> None:
    session = Session(tmp_path / "project", Loader(payload(workspace("alpha"))))
    offsets = {"workspaces": 10, "board": 30, "timeline": 55, "flow": 80}
    session.set_area("board")
    session.reveal_pending(offsets, 10, 100)
    assert session.scroll == 30
    assert session.pending_reveal is None

    session.set_area("timeline")
    session.reveal_pending(offsets, 10, 100)
    assert session.scroll == 55

    session.set_area("workspaces")
    session.reveal_pending(offsets, 10, 100)
    assert session.scroll == 10

    session.set_area("workspaces")
    session.reveal_pending(offsets, 10, 100)
    assert session.scroll == 10

    session.set_area("flow")
    session.reveal_pending(offsets, 100, 100)
    assert session.scroll == 10
    assert session.pending_reveal is None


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

    assert session.error == "missing script"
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
