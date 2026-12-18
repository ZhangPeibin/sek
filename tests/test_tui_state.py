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
    assert state.action_for_key("g") == "toggle-view"
    assert state.action_for_key("r") == "refresh"
    assert state.action_for_key("q") == "quit"
    assert state.action_for_key("ctrl-c") == "quit"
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
    session.scroll_by(1, 4)
    assert session.active_scroll() == 4
    assert session.view_scrolls["overview"] == 4
    session.set_view("tracking")
    session.scroll_by(0, 4)
    assert session.scroll == 0
    session.scroll_by(1, 4)
    assert session.scroll == 4
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.scroll == 0
    session.move_selection(1)
    assert session.selected_slug == "beta"
    session.move_selection(-1)
    assert session.selected_slug == "alpha"
    session.scroll_by(-1, 4)
    assert session.scroll == 0
    session.scroll_by(1, 100)
    session.clamp_scroll(5, 8)
    assert session.scroll == 3


def test_session_graph_view_toggle_refresh_and_workspace_switch(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    session = Session(tmp_path / "project", loader)
    assert session.view == "overview"
    session.toggle_view()
    assert session.view == "graph"
    session.toggle_view()
    assert session.view == "tracking"
    session.scroll = 4
    session.toggle_view()
    assert session.view == "graph"
    assert session.active_scroll() == 0
    session.scroll_by(1, 5)
    assert session.graph_scroll == 5
    assert session.scroll == 4

    loader.data = payload(workspace("alpha", status="done"), workspace("beta"))
    assert session.refresh() is True
    assert session.view == "graph"
    assert session.selected_slug == "alpha"
    assert session.error is None

    session.move_selection(0)
    assert session.selected_slug == "alpha"
    session.toggle_view()
    assert session.view == "tracking"
    assert session.active_scroll() == 4

    session.toggle_view()
    session.graph_scroll = 2
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.view == "graph"
    assert session.graph_scroll == 0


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
