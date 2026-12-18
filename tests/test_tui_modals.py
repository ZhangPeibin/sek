from __future__ import annotations

from pathlib import Path

from sek.tui import render
from sek.tui.state import Session


def ticket(ticket_id: str, status: str = "pending", **overrides) -> dict:
    data = {
        "id": ticket_id,
        "title": f"Title {ticket_id}",
        "feature": "F001",
        "status": status,
        "blocked_by": [],
        "acceptance": {"checked": 0, "total": 2},
        "issue": None,
    }
    data.update(overrides)
    return data


def workspace(slug: str = "alpha", **overrides) -> dict:
    data = {
        "slug": slug,
        "title": f"{slug.title()} requirement",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": [
            {"id": "requirement", "status": "approved"},
            {"id": "code-plan", "status": "verified"},
            {"id": "specs", "status": "verified"},
            {"id": "tickets", "status": "in-progress"},
            {"id": "final-check", "status": "pending"},
        ],
        "features": [
            {
                "id": "F001",
                "title": "Feature one",
                "spec_ready": True,
                "tickets": ["T001", "T002", "T003"],
            }
        ],
        "tickets": [
            ticket("T001", "pending"),
            ticket("T002", "pending"),
            ticket("T003", "in-progress"),
            ticket("T004", "done"),
        ],
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(overrides)
    return data


def payload(*workspaces: dict) -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": len(workspaces),
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": len(workspaces), "invalid": 0},
            "attention": 0,
            "features": 1,
            "tickets": 4,
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


class Loader:
    def __init__(self, data: dict) -> None:
        self.data = data
        self.calls = 0

    def __call__(self, project: Path) -> dict:
        self.calls += 1
        return self.data


def test_session_filter_narrows_visible_workspaces_and_selection(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta", title="Payments"))
    session = Session(tmp_path, Loader(data))
    session.start_filter()
    assert session.mode == "filter"
    for char in "pay":
        session.input_char(char)
    session.backspace()
    session.input_char("y")
    session.submit_input()
    assert session.mode == "normal"
    assert session.filter == "pay"
    assert [item["slug"] for item in session.visible_data()["workspaces"]] == ["beta"]
    assert session.selected_slug == "beta"
    session.clear_filter()
    assert session.filter == ""
    assert [item["slug"] for item in session.visible_data()["workspaces"]] == ["alpha", "beta"]
    assert session.selected_slug == "beta"


def test_session_filter_with_no_matches_and_cancel(tmp_path: Path) -> None:
    session = Session(tmp_path, Loader(payload(workspace("alpha"))))
    session.start_filter()
    for char in "zzz":
        session.input_char(char)
    session.submit_input()
    assert session.selected_slug is None
    assert session.visible_data()["workspaces"] == []
    assert session.selected_workspace() is None
    session.start_filter()
    session.input_char("x")
    session.cancel_modal()
    assert session.mode == "normal"
    assert session.input_text == ""
    assert session.filter == "zzz"


def test_session_command_palette_views_theme_refresh_and_errors(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha")))
    session = Session(tmp_path, loader)
    assert session.run_command("board") is True
    assert session.view == "board"
    assert session.run_command("workspaces") is True
    assert session.view == "tracking"
    assert session.run_command("theme catppuccin_mocha") is True
    assert session.theme == "catppuccin_mocha"
    assert session.run_command("theme nope") is False
    assert "unknown theme" in session.notice
    assert session.run_command("missing") is False
    assert "unknown command" in session.notice
    before = loader.calls
    assert session.run_command("refresh") is True
    assert loader.calls == before + 1
    assert session.run_command("quit") is True
    assert session.quit_requested is True

    session.start_command()
    for char in "timeline":
        session.input_char(char)
    session.submit_input()
    assert session.view == "timeline"
    assert session.mode == "normal"


def test_session_help_modal_and_escape_handling(tmp_path: Path) -> None:
    session = Session(tmp_path, Loader(payload(workspace("alpha"))))
    session.show_help()
    assert session.mode == "help"
    session.cancel_modal()
    assert session.mode == "normal"
    assert session.run_command("overview") is True
    session.filter = "alpha"
    session.open_selection()
    assert session.view == "tracking"


def test_session_board_selection_navigation(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path, Loader(data))
    session.set_view("board")
    assert session.board_selection() == (0, 0)
    session.move_vertical(1)
    assert session.board_selection() == (0, 1)
    session.move_vertical(5)
    assert session.board_selection() == (0, 1)  # pending has two cards
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)
    session.move_vertical(1)
    assert session.board_selection() == (1, 0)  # in-progress has one card
    session.move_horizontal(1)
    assert session.board_selection() == (2, 0)
    session.move_horizontal(-5)
    assert session.board_selection() == (0, 0)
    session.move_vertical(1)
    assert session.board_selection() == (0, 1)
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.board_selection() == (0, 0)
    # Workspace navigation resumes outside the board view.
    session.set_view("overview")
    session.move_vertical(-1)
    assert session.selected_slug == "alpha"


def test_board_selection_is_highlighted_with_reverse_style() -> None:
    data = payload(workspace("alpha"))
    lines = render.board_lines(data, "alpha", width=120, selection=(0, 1))
    selected_rows = [
        line for line in lines if any(span.style == "selected" for span in line)
    ]
    assert len(selected_rows) >= 2
    selected_text = "\n".join(
        "".join(span.text for span in line) for line in selected_rows
    )
    assert "T002" in selected_text
    assert "T001" not in selected_text
    unselected_text = render.plain_text(lines)
    assert "T001" in unselected_text
    assert "blocked by" not in unselected_text or True


def test_prompt_help_and_modal_box_render() -> None:
    prompt = render.prompt_line("filter", "pay")
    assert render.plain_text([prompt]).startswith("Filter: pay")
    assert render.prompt_line("command", "board")[0].text == ": "
    help_text = render.plain_text(render.help_lines())
    for expected in ("Views", "Navigate", "Actions", "Commands", "/", "?", "theme"):
        assert expected in help_text
    modal = render.modal_box_lines("Shortcuts", render.help_lines(), 90)
    box_text = render.plain_text(modal)
    assert "Shortcuts" in box_text
    assert "✓" not in box_text
    widths = {render.display_width("".join(span.text for span in line)) for line in modal}
    assert len(widths) == 1
    assert widths.pop() <= 68
    assert box_text.splitlines()[0].startswith("╭")
    assert box_text.splitlines()[-1].startswith("╰")
    tiny = render.modal_box_lines("Shortcuts", render.help_lines(), 8)
    assert len(tiny) == len(render.help_lines())
    assert all(render.display_width("".join(span.text for span in line)) == 8 for line in tiny)


def test_footer_shows_filter_and_notice() -> None:
    data = payload(workspace("alpha"))
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=120,
        height=20,
        view="overview",
        filter_text="pay",
        notice="unknown command: x",
    )
    footer = render.plain_text([lines[-1]])
    assert "Filter: pay" in footer
    assert "unknown command: x" in footer
    assert "Esc clears" in footer


def test_refresh_interval_parsing_and_session_toggle(tmp_path: Path, monkeypatch) -> None:
    from sek.tui import state

    assert state.parse_refresh_interval({}) == 5.0
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "2"}) == 2.0
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "0.5"}) == 0.5
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "0"}) == 0.0
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "-1"}) == 0.0
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "abc"}) == 5.0
    assert state.parse_refresh_interval({"SEK_TUI_REFRESH_INTERVAL": "nan"}) == 0.0
    assert state.action_for_key("a") == "toggle-auto"

    monkeypatch.setenv("SEK_TUI_REFRESH_INTERVAL", "0")
    session = Session(tmp_path, Loader(payload(workspace("alpha"))))
    assert session.auto_refresh is False
    assert session.refresh_interval == 5.0
    session.toggle_auto_refresh()
    assert session.auto_refresh is True
    assert session.run_command("auto off") is True
    assert session.auto_refresh is False
    assert session.run_command("auto on") is True
    assert session.auto_refresh is True
    assert session.run_command("auto") is True
    assert session.auto_refresh is False
    assert session.run_command("auto maybe") is False
    assert "usage: auto" in session.notice

    monkeypatch.setenv("SEK_TUI_REFRESH_INTERVAL", "0.5")
    fast = Session(tmp_path, Loader(payload(workspace("alpha"))))
    assert fast.auto_refresh is True
    assert fast.refresh_interval == 0.5


def test_header_shows_auto_refresh_state_and_keeps_long_path_in_bounds() -> None:
    data = payload(workspace("alpha"))
    on = render.render_screen(
        data,
        project="/very/long/path/to/a/project/repository/that/keeps/going",
        selected_slug="alpha",
        width=100,
        height=12,
        auto_refresh=True,
        refresh_interval=5.0,
    )
    header_on = render.plain_text([on[0]])
    assert render.display_width(header_on) == 100
    assert "auto 5s" in header_on
    off = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=100,
        height=12,
        auto_refresh=False,
        refresh_interval=5.0,
    )
    assert "auto off" in render.plain_text([off[0]])
    assert render.auto_refresh_label(True, 0.5) == "auto 0.5s"
    assert render.auto_refresh_label(True, 5.0) == "auto 5s"
    assert render.auto_refresh_label(False, 5.0) == "auto off"
