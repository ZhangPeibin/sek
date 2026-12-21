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


def test_overview_feature_columns_are_aligned() -> None:
    first = workspace(
        "alpha",
        features=[
            {"id": "F1", "title": "Short", "spec_ready": True, "tickets": ["T001"]},
            {
                "id": "F002",
                "title": "A much longer feature title that needs fitting",
                "spec_ready": False,
                "tickets": ["T002", "T003"],
            },
        ],
    )
    second = workspace(
        "beta",
        features=[
            {"id": "F10", "title": "Another", "spec_ready": True, "tickets": ["T001"]},
        ],
    )
    data = payload(first, second)
    lines = render.overview_lines(data, "alpha", width=100)
    texts = render.plain_text(lines).splitlines()
    section = next(i for i, line in enumerate(texts) if line.startswith("Features ─"))
    rows = texts[section + 2 : section + 5]
    assert len(rows) == 3
    assert all(render.display_width(row) <= 100 for row in rows)
    spec_columns = {row.index("[spec") for row in rows}
    bar_columns = {
        min(index for index, char in enumerate(row) if char in "█░")
        for row in rows
    }
    slug_columns = {
        row.index(slug) for row, slug in zip(rows, ("alpha", "alpha", "beta"))
    }
    assert len(spec_columns) == 1
    assert len(bar_columns) == 1
    assert len(slug_columns) == 1
    bar_column = bar_columns.pop()
    tickets = [row[bar_column + 9 :].split()[0] for row in rows]
    assert tickets == ["1/1", "0/2", "1/1"]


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


def test_area_header_and_footer_highlight_active_area() -> None:
    active = render.area_header("board", True, 50)
    assert "▌ Board" in render.plain_text([active])
    assert "active" in render.plain_text([active])
    assert any(span.style == "area_board" for span in active)
    inactive = render.area_header("board", False, 50)
    assert "▌" not in render.plain_text([inactive])
    assert "active" not in render.plain_text([inactive])
    styles = {
        area: next(
            span.style
            for span in render.area_header(area, False, 20)
            if span.text == render.AREA_TITLES[area]
        )
        for area in render.AREA_TITLES
    }
    assert styles == {
        "workspaces": "area_workspaces",
        "board": "area_board",
        "timeline": "area_timeline",
        "flow": "area_flow",
    }

    assert "j/k workspace" in render.plain_text([render.footer_line("workspaces")])
    assert "h/l column" in render.plain_text([render.footer_line("board")])
    assert "Enter workspaces" in render.plain_text([render.footer_line("timeline")])
    assert "g workspaces" in render.plain_text([render.footer_line("flow")])
    assert "Tab areas" in render.plain_text([render.footer_line("workspaces")])


def test_left_right_layout_has_project_workspace_list_and_areas() -> None:
    data = payload(
        workspace(
            "alpha",
            attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"},
            updated_at="2026-12-17T10:00:00Z",
        ),
        workspace("beta", title="Beta requirement", updated_at="2026-12-18T09:30:00Z"),
    )
    width, height = 140, 50
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=width,
        height=height,
        active_area="workspaces",
    )
    screen_text = text(lines)
    left_text = "\n".join(line[:44] for line in screen_text.splitlines())
    assert "▌ PROJECT" in screen_text
    assert "▌ WORKSPACES" in screen_text
    assert "SPEC STATUS" not in screen_text
    assert "project /tmp/project" in left_text
    assert "Progress " in left_text
    for expected in ("Done", "In progress", "Attention", "Features", "Tickets", "Published", "Status"):
        assert expected in left_text
    assert "beta" in left_text and "alpha" in left_text
    assert left_text.index("beta") < left_text.index("alpha")
    assert "12-18 09:30" in left_text and "12-17 10:00" in left_text
    assert "!" in left_text
    assert "F001" not in left_text
    assert "▌ WORKSPACES  active" in left_text
    assert "▌ Workspaces" not in screen_text
    assert "  Workspaces ─" in screen_text
    assert "  Board ─" in screen_text
    assert "  Timeline ─" in screen_text
    assert "  Flow ─" in screen_text
    assert "First done ticket" in screen_text

    inner_w, _ = render.frame_inner_size(width, height)
    left_w, right_w = render.column_widths(inner_w)
    assert left_w == 44
    assert right_w > 60
    area_lines, offsets = render.area_layout(
        data, "alpha", width=right_w, active_area="board"
    )
    assert offsets["workspaces"] < offsets["board"] < offsets["timeline"] < offsets["flow"]
    area_text = text(area_lines)
    assert "▌ Board" in area_text
    assert "▌ Workspaces" not in area_text
    assert "Flow" in area_text
    assert "Ticket flow" not in area_text

    # Scrolling the right column keeps the left project and workspace list fixed.
    inner_h = render.frame_inner_size(width, height)[1]
    main_rows = render.main_height(inner_h, inner_w)
    scrolled = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=width,
        height=height,
        active_area="board",
        scroll=offsets["board"],
    )
    scrolled_text = text(scrolled)
    assert "▌ PROJECT" in scrolled_text
    assert "WORKSPACES" in scrolled_text
    assert "▌ WORKSPACES" not in scrolled_text
    assert "▌ Board" in scrolled_text
    assert len(scrolled_text.splitlines()) == height
    assert main_rows > 0


def test_right_areas_render_single_section_title() -> None:
    data = payload(workspace())
    lines, offsets = render.area_layout(data, "alpha", width=100)
    workspaces = text(lines[offsets["workspaces"] : offsets["board"]])
    board = text(lines[offsets["board"] : offsets["timeline"]])
    timeline = text(lines[offsets["timeline"] : offsets["flow"]])
    flow = text(lines[offsets["flow"] :])
    assert workspaces.count("Workspaces") == 1
    assert board.count("Board") == 1
    assert "◆ Alpha requirement" in board
    assert timeline.count("Timeline") == 1
    assert "Stage progress" not in timeline
    assert flow.count("Flow") == 1
    assert "Ticket flow" not in flow
    assert "◆ Alpha requirement" in flow


def test_focus_marker_moves_between_left_list_and_right_areas() -> None:
    data = payload(workspace())
    expected_active = {
        "workspaces": "▌ WORKSPACES  active",
        "board": "▌ Board",
        "timeline": "▌ Timeline",
        "flow": "▌ Flow",
    }
    for area, marker in expected_active.items():
        screen_text = text(
            render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=140,
                height=80,
                active_area=area,
            )
        )
        assert marker in screen_text
        assert "  Workspaces ─" in screen_text
        assert "▌ Workspaces" not in screen_text
        if area == "workspaces":
            assert "▌ Board" not in screen_text
            assert "▌ Timeline" not in screen_text
            assert "▌ Flow" not in screen_text
        else:
            assert "▌ WORKSPACES" not in screen_text


def test_right_areas_follow_selected_workspace() -> None:
    alpha = workspace("alpha", title="Alpha requirement")
    beta = workspace(
        "beta",
        title="Beta requirement",
        features=[
            {
                "id": "F009",
                "title": "Beta feature",
                "spec_ready": False,
                "tickets": ["T009"],
            }
        ],
        tickets=[ticket("T009", title="Beta ticket")],
    )
    data = payload(alpha, beta)
    alpha_lines, offsets = render.area_layout(data, "alpha", width=80)
    beta_lines, beta_offsets = render.area_layout(data, "beta", width=80)
    alpha_workspaces = text(alpha_lines[offsets["workspaces"] : offsets["board"]])
    beta_workspaces = text(beta_lines[beta_offsets["workspaces"] : beta_offsets["board"]])
    assert "Alpha requirement" in alpha_workspaces
    assert "Beta feature" not in alpha_workspaces
    assert "Beta requirement" in beta_workspaces
    assert "Beta feature" in beta_workspaces
    assert "Alpha requirement" not in beta_workspaces

    alpha_board = text(alpha_lines[offsets["board"] : offsets["timeline"]])
    beta_board = text(beta_lines[beta_offsets["board"] : beta_offsets["timeline"]])
    assert "T001" in alpha_board and "T009" not in alpha_board
    assert "T009" in beta_board and "T001" not in beta_board

    alpha_flow = text(alpha_lines[offsets["flow"] :])
    beta_flow = text(beta_lines[beta_offsets["flow"] :])
    assert "T001" in alpha_flow and "T009" not in alpha_flow
    assert "T009" in beta_flow and "T001" not in beta_flow

    alpha_timeline = text(alpha_lines[offsets["timeline"] : offsets["flow"]])
    beta_timeline = text(beta_lines[beta_offsets["timeline"] : beta_offsets["flow"]])
    assert "Alpha requirement" in alpha_timeline and "Beta requirement" in alpha_timeline
    assert "Alpha requirement" in beta_timeline and "Beta requirement" in beta_timeline


def test_narrow_width_falls_back_to_single_column() -> None:
    data = payload(workspace())
    width, height = 80, 40
    inner_w, _ = render.frame_inner_size(width, height)
    assert render.column_widths(inner_w) == (0, inner_w)
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=width,
        height=height,
    )
    screen_text = text(lines)
    assert "▌ PROJECT" in screen_text
    assert "▌ WORKSPACES  active" in screen_text
    assert "▌ Workspaces" not in screen_text
    assert "  Workspaces ─" in screen_text
    assert len(screen_text.splitlines()) == height


def test_left_workspace_list_sorts_by_updated_and_keeps_selection_visible() -> None:
    workspaces = []
    for index in range(12):
        month = 12
        day = 28 - index
        workspaces.append(
            workspace(
                f"ws{index:02d}",
                features=[],
                updated_at=f"2026-{month:02d}-{day:02d}T10:00:00Z",
            )
        )
    workspaces.append(
        workspace("ws-newest", features=[], updated_at="2026-12-31T10:00:00Z")
    )
    workspaces.append(workspace("ws-missing", features=[], updated_at=None))
    data = payload(*workspaces)
    lines = render.left_column_lines(
        data,
        "/tmp/project",
        "ws00",
        width=40,
        height=18,
        active=True,
    )
    assert len(lines) <= 18
    rendered = text(lines)
    assert "▌ PROJECT" in rendered
    assert "▌ WORKSPACES  active" in rendered
    assert "ws00" in rendered
    assert "more" in rendered
    assert rendered.index("ws-newest") < rendered.index("ws00")

    full = render.plain_text(
        render._left_workspace_lines(data, "ws00", 40)
    )
    assert full.index("ws-newest") < full.index("ws00")
    assert full.index("ws00") < full.index("ws-missing")
    selected = [
        line
        for line in render._left_workspace_lines(data, "ws00", 40)
        if any(span.style == "selected" for span in line)
    ]
    assert len(selected) == 1
    assert "ws00" in render.plain_text(selected)


def test_render_screen_shows_one_page_with_active_footer() -> None:
    data = payload(
        workspace(
            attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"}
        )
    )
    inner_w, _ = render.frame_inner_size(120, 40)
    _, offsets = render.page_layout(data, "alpha", width=inner_w, active_area="board")
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=120,
        height=40,
        active_area="board",
        scroll=offsets["board"],
    )
    screen_text = text(lines)
    assert "1 Overview" not in screen_text
    assert "2 Workspaces" not in screen_text
    assert "5 Flow" not in screen_text
    assert "/tmp/project" in screen_text
    assert "h/l column" in screen_text
    assert "▌ Board" in screen_text
    # The full body still contains every area even when the viewport is short.
    full = text(render.page_lines(data, "alpha", width=120, active_area="board"))
    for expected in ("Workspaces", "Board", "Timeline", "Flow"):
        assert expected in full
    assert "Ticket flow" not in full



def test_focus_scroll_reveals_area_and_overview_returns_to_top(tmp_path: Path) -> None:
    data = payload(workspace())
    session = Session(tmp_path / "project", lambda project: data)
    width, height = 120, 20
    inner_w, inner_h = render.frame_inner_size(width, height)
    main_rows = render.main_height(inner_h, inner_w)
    session.set_area("flow")
    left_w, right_w = render.column_widths(inner_w)
    assert left_w > 0
    content, offsets = render.area_layout(
        data,
        session.selected_slug,
        width=right_w,
        active_area=session.active_area,
    )
    session.reveal_pending(offsets, main_rows, len(content))
    session.clamp_scroll(main_rows, len(content))
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug=session.selected_slug,
        scroll=session.scroll,
        width=width,
        height=height,
        active_area=session.active_area,
    )
    screen_text = text(lines)
    assert "▌ Flow" in screen_text
    assert "Ticket flow" not in screen_text
    assert "g workspaces" in screen_text

    assert session.run_command("dashboard") is True
    top = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug=session.selected_slug,
        scroll=session.scroll,
        width=width,
        height=height,
        active_area=session.active_area,
    )
    top_text = text(top)
    assert "▌ PROJECT" in top_text
    assert "WORKSPACES" in top_text
    assert "▌ WORKSPACES" not in top_text
    assert "g workspaces" in top_text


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


def test_state_supports_areas_and_area_keys() -> None:
    assert state.action_for_key("1") == "area-workspaces"
    assert state.action_for_key("2") == "area-board"
    assert state.action_for_key("3") == "area-timeline"
    assert state.action_for_key("4") == "area-flow"
    assert state.action_for_key("5") is None
    assert state.action_for_key("tab") == "next-area"
    assert state.action_for_key("shift-tab") == "prev-area"
    assert state.AREAS == ("workspaces", "board", "timeline", "flow")
    assert app._map_key(ord("2")) == "area-board"
    assert app._map_key(ord("4")) == "area-flow"
    assert app._map_key(ord("5")) is None
    assert app._map_key(9) == "next-area"
    assert app._map_key(353) == "prev-area"
    assert app._map_key(ord("g")) == "toggle-flow"


def test_session_cycles_areas_and_keeps_single_scroll(tmp_path: Path) -> None:
    data = payload(workspace())
    session = Session(tmp_path / "project", lambda project: data)
    assert session.active_area == "workspaces"
    session.scroll_by(1, 5)
    assert session.scroll == 5
    session.cycle_area(1)
    assert session.active_area == "board"
    assert session.pending_reveal == "board"
    assert session.scroll == 5
    session.cycle_area(3)
    assert session.active_area == "workspaces"
    session.cycle_area(-1)
    assert session.active_area == "flow"
    session.set_area("unknown")
    assert session.active_area == "flow"
    session.set_area("timeline")
    assert session.active_area == "timeline"
    assert session.scroll == 5
    session.cycle_area(1)
    assert session.active_area == "flow"
    session.cycle_area(1)
    assert session.active_area == "workspaces"

