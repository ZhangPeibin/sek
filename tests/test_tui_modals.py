from __future__ import annotations

from pathlib import Path

from sek.tui import render, theme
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


def test_session_command_palette_areas_theme_refresh_and_errors(tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha")))
    saved: list[str] = []
    session = Session(
        tmp_path,
        loader,
        theme_loader=lambda: "tokyo_night_day",
        theme_saver=saved.append,
    )
    assert session.run_command("run") is True
    assert session.active_area == "run"
    assert session.run_command("board") is False
    assert session.active_area == "run"
    assert "unknown command" in session.notice
    assert session.run_command("plan") is True
    assert session.active_area == "plan"
    assert session.run_command("portfolio") is True
    assert session.active_area == "portfolio"
    assert session.run_command("g") is False
    assert session.run_command("theme catppuccin_mocha") is True
    assert session.theme == "catppuccin_mocha"
    assert saved == ["catppuccin_mocha"]
    assert session.run_command("theme nope") is False
    assert "unknown theme" in session.notice
    assert session.theme == "catppuccin_mocha"
    assert saved == ["catppuccin_mocha"]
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
    assert session.active_area == "timeline"
    assert session.mode == "normal"
    session.scroll = 20
    session.start_command()
    for char in "overview":
        session.input_char(char)
    session.submit_input()
    assert session.active_area == "portfolio"
    assert session.scroll == 0


def test_theme_selector_wraps_previews_cancels_and_applies(tmp_path: Path) -> None:
    saved: list[str] = []
    session = Session(
        tmp_path,
        Loader(payload(workspace("alpha"))),
        theme_loader=lambda: "tokyo_night_day",
        theme_saver=saved.append,
    )
    names = theme.theme_names()
    assert session.run_command("theme") is True
    assert session.mode == "theme-select"
    assert session.theme == "tokyo_night_day"
    assert session.theme_selector_index == 0
    session.move_theme_selection(-1)
    assert session.theme == names[-1]
    assert session.theme_selector_index == len(names) - 1
    session.move_theme_selection(1)
    assert session.theme == names[0]
    session.move_theme_selection(1)
    assert session.theme == names[1]
    session.cancel_modal()
    assert session.mode == "normal"
    assert session.theme == "tokyo_night_day"
    assert saved == []

    assert session.run_command("themes") is True
    assert session.mode == "theme-select"
    assert session.theme_selector_index == 0
    session.move_theme_selection(1)
    chosen = session.theme
    assert session.confirm_theme_selection() is True
    assert session.mode == "normal"
    assert session.theme == chosen
    assert saved == [chosen]
    assert session.notice == ""
    assert session.confirm_theme_selection() is False

    other = Session(
        tmp_path,
        Loader(payload(workspace("alpha"))),
        theme_loader=lambda: "dracula",
        theme_saver=saved.append,
    )
    other.run_command("theme")
    assert other.theme_selector_index == names.index("dracula")


def test_theme_save_failure_keeps_session_theme_and_sets_notice(tmp_path: Path) -> None:
    def failing_save(name: str) -> None:
        raise OSError("disk full")

    session = Session(
        tmp_path,
        Loader(payload(workspace("alpha"))),
        theme_loader=lambda: "tokyo_night_day",
        theme_saver=failing_save,
    )
    assert session.run_command("theme dracula") is True
    assert session.theme == "dracula"
    assert "could not save theme" in session.notice
    assert "disk full" in session.notice

    session.theme = "tokyo_night_day"
    session.notice = ""
    assert session.run_command("theme") is True
    session.move_theme_selection(1)
    chosen = session.theme
    assert session.confirm_theme_selection() is True
    assert session.mode == "normal"
    assert session.theme == chosen
    assert "could not save theme" in session.notice


def test_theme_save_failure_notice_renders_in_footer(tmp_path: Path) -> None:
    def failing_save(name: str) -> None:
        raise OSError("disk full")

    data = payload(workspace("alpha"))
    session = Session(
        tmp_path,
        Loader(data),
        theme_loader=lambda: "tokyo_night_day",
        theme_saver=failing_save,
    )
    session.run_command("theme dracula")
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=120,
        height=20,
        active_area=session.active_area,
        notice=session.notice,
    )
    footer = render.plain_text([lines[-3]])
    assert "could not save theme" in footer
    assert "disk full" in footer


def test_theme_selector_rendering_lists_labels_highlight_and_window() -> None:
    names = theme.theme_names()
    all_lines = render.theme_selector_lines("dracula")
    assert len(all_lines) == len(names)
    all_text = render.plain_text(all_lines)
    for name in names:
        resolved = theme.resolve(name)
        assert resolved is not None
        assert resolved.label in all_text
    selected = [line for line in all_lines if any(span.style == "selected" for span in line)]
    assert len(selected) == 1
    assert "Dracula" in render.plain_text(selected)
    assert render.plain_text(all_lines).startswith("  Tokyo Night Day")

    window = render.theme_selector_lines("github_dark", max_rows=5)
    assert len(window) == 5
    assert "GitHub Dark" in render.plain_text(window)
    assert "Tokyo Night Day" not in render.plain_text(window)
    modal = render.modal_box_lines("Themes", all_lines, 80)
    assert "Themes" in render.plain_text(modal)
    widths = {
        render.display_width("".join(span.text for span in line)) for line in modal
    }
    assert len(widths) == 1 and widths.pop() <= 68
    narrow = render.modal_box_lines("Themes", render.theme_selector_lines("nord", max_rows=3), 20)
    assert all(
        render.display_width("".join(span.text for span in line)) <= 20
        for line in narrow
    )


def test_session_help_modal_and_escape_handling(tmp_path: Path) -> None:
    session = Session(tmp_path, Loader(payload(workspace("alpha"))))
    session.show_help()
    assert session.mode == "help"
    session.cancel_modal()
    assert session.mode == "normal"
    assert session.run_command("overview") is True
    session.set_area("portfolio")
    session.open_selection()
    assert session.active_area == "portfolio"
    session.set_area("run")
    session.open_selection()
    assert session.active_area == "plan"
    session.set_area("timeline")
    session.open_selection()
    assert session.active_area == "plan"
    session.set_area("flow")
    session.open_selection()
    assert session.active_area == "flow"
    session.set_area("plan")
    session.open_selection()
    assert session.active_area == "plan"


def test_session_board_selection_navigation(tmp_path: Path) -> None:
    data = payload(workspace("alpha"), workspace("beta"))
    session = Session(tmp_path, Loader(data))
    session.set_area("run")
    assert session.board_selection() == (0, 0)
    session.move_vertical(1)
    assert session.board_selection() == (0, 0)  # in-progress lane has one card
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)  # verifying lane is empty
    session.move_vertical(1)
    assert session.board_selection() == (1, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (2, 0)  # ready lane starts at T001
    session.move_vertical(1)
    assert session.board_selection() == (2, 1)  # ready lane has T002 too
    session.move_vertical(5)
    assert session.board_selection() == (2, 1)
    session.move_horizontal(1)
    assert session.board_selection() == (3, 0)  # failed/retry lane is empty
    session.move_horizontal(5)
    assert session.board_selection() == (5, 0)  # verified lane has T004
    session.move_horizontal(-10)
    assert session.board_selection() == (0, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (2, 0)
    session.move_vertical(1)
    session.move_horizontal(-1)
    assert session.board_selection() == (1, 0)
    assert session.selected_slug == "alpha"  # h/l does not move workspace
    session.set_area("plan")
    session.move_selection(1)
    assert session.selected_slug == "beta"
    assert session.board_selection() == (0, 0)
    # Workspace navigation resumes in the Plan area.
    session.move_vertical(-1)
    assert session.selected_slug == "alpha"


def test_board_selection_is_highlighted_with_reverse_style() -> None:
    data = payload(workspace("alpha"))
    lines = render.run_lines(data, "alpha", width=120, selection=(2, 1))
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


def test_prompt_help_and_modal_box_render() -> None:
    prompt = render.prompt_line("filter", "pay")
    assert render.plain_text([prompt]).startswith("Filter: pay")
    assert render.prompt_line("command", "board")[0].text == ": "
    help_text = render.plain_text(render.help_lines())
    for expected in (
        "Areas",
        "Navigate",
        "Actions",
        "Commands",
        "Tab / Shift-Tab",
        "1-4",
        "g",
        "Enter",
        "PgUp/PgDn",
        "/",
        "?",
        "theme",
    ):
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
        active_area="portfolio",
        filter_text="pay",
        notice="unknown command: x",
    )
    footer = render.plain_text([lines[-3]])
    assert "Filter: pay" in footer
    assert "unknown command: x" in footer
    assert "Esc clears" in footer
    assert render.plain_text([lines[-2]]).strip("│ ") == ""
    assert render.plain_text([lines[-1]]).startswith("╰")


def test_prompt_replaces_footer_inside_outer_frame() -> None:
    data = payload(workspace("alpha"))
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=120,
        height=20,
        active_area="portfolio",
        prompt=("filter", "pay"),
    )
    assert render.plain_text([lines[-1]]).startswith("╰")
    assert render.plain_text([lines[-2]]).strip("│ ") == ""
    assert "Filter: pay" in render.plain_text([lines[-3]])
    assert lines[-3][0].text == "│" and lines[-3][-1].text == "│"
