from __future__ import annotations

from sek.tui import graph, render


def ticket(ticket_id: str, *, status: str = "pending", blocked_by=None, title=None, issue=None) -> dict:
    return {
        "id": ticket_id,
        "title": title or f"Ticket {ticket_id}",
        "feature": "F001",
        "status": status,
        "blocked_by": list(blocked_by or []),
        "acceptance": {"checked": 0, "total": 2},
        "issue": issue,
    }


def workspace(tickets: list[dict], slug: str = "demo", **extra) -> dict:
    data = {
        "slug": slug,
        "title": "Demo workspace",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": [{"id": "requirement", "status": "approved"}],
        "features": [{"id": "F001", "title": "Demo feature", "spec_ready": True, "tickets": [t["id"] for t in tickets]}],
        "tickets": tickets,
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(extra)
    return data


def data_for(*tickets: dict, slug: str = "demo", **extra) -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": 1,
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 1, "invalid": 0},
            "attention": 0,
            "features": 1,
            "tickets": len(tickets),
            "published_issues": 0,
        },
        "workspaces": [workspace(list(tickets), slug=slug, **extra)],
    }


def graph_text(data: dict, *, width: int = 100, **kwargs) -> str:
    return render.plain_text(
        render.graph_lines(data, "demo", width=width, **kwargs)
    )


def test_build_graph_single_chain() -> None:
    layout = graph.build_graph(
        workspace(
            [
                ticket("T001", status="done"),
                ticket("T002", status="in-progress", blocked_by=["T001"]),
                ticket("T003", blocked_by=["T002"]),
            ]
        )
    )
    assert [[item["id"] for item in level] for level in layout.levels] == [
        ["T001"],
        ["T002"],
        ["T003"],
    ]
    assert layout.edges == [("T001", "T002"), ("T002", "T003")]
    assert layout.missing == []
    assert layout.cycle_nodes == []


def test_build_graph_multiple_blockers_branches_and_disconnected_roots() -> None:
    layout = graph.build_graph(
        workspace(
            [
                ticket("T001"),
                ticket("T002", blocked_by=["T001"]),
                ticket("T003", blocked_by=["T001", "T002"]),
                ticket("T004"),
                ticket("T005", blocked_by=["T004"]),
            ]
        )
    )
    assert [[item["id"] for item in level] for level in layout.levels] == [
        ["T001", "T004"],
        ["T002", "T005"],
        ["T003"],
    ]
    assert layout.edges == [
        ("T001", "T002"),
        ("T001", "T003"),
        ("T002", "T003"),
        ("T004", "T005"),
    ]


def test_build_graph_missing_blockers_and_cycle() -> None:
    layout = graph.build_graph(
        workspace(
            [
                ticket("T001", blocked_by=["T999"]),
                ticket("T002", blocked_by=["T003"]),
                ticket("T003", blocked_by=["T002"]),
            ]
        )
    )
    assert layout.missing == [("T001", "T999")]
    assert layout.cycle_nodes == ["T002", "T003"]
    assert ("T002", "T003") in layout.edges
    assert ("T003", "T002") in layout.edges
    all_ids = {item["id"] for level in layout.levels for item in level}
    assert all_ids == {"T001", "T002", "T003"}


def test_build_graph_ignores_duplicate_blockers_and_self_loop_is_safe() -> None:
    layout = graph.build_graph(
        workspace(
            [
                ticket("T001", blocked_by=["T002", "T002", "T001"]),
                ticket("T002"),
            ]
        )
    )
    assert layout.edges == [("T001", "T001"), ("T002", "T001")]
    assert layout.cycle_nodes == ["T001"]
    assert {item["id"] for level in layout.levels for item in level} == {"T001", "T002"}


def test_build_graph_cycle_excludes_downstream_nodes() -> None:
    layout = graph.build_graph(
        workspace(
            [
                ticket("T001", blocked_by=["T002"]),
                ticket("T002", blocked_by=["T001"]),
                ticket("T003", blocked_by=["T001"]),
            ]
        )
    )
    assert layout.cycle_nodes == ["T001", "T002"]
    assert layout.level_of["T003"] > layout.level_of["T001"]
    text = graph_text(data_for(
        ticket("T001", blocked_by=["T002"]),
        ticket("T002", blocked_by=["T001"]),
        ticket("T003", blocked_by=["T001"]),
    ))
    assert "Cycle detected among: T001, T002\n" in text
    assert "Cycle detected among: T001, T002, T003" not in text
    assert "T003" in text


def test_graph_lines_wide_layout_edges_and_status_colors() -> None:
    data = data_for(
        ticket("T001", status="done"),
        ticket("T002", status="in-progress", blocked_by=["T001"]),
        ticket("T003", status="pending", blocked_by=["T001", "T002"]),
        ticket("T004", status="pending"),
    )
    lines = render.graph_lines(data, "demo", width=100)
    text = render.plain_text(lines)
    assert "Ticket flow" in text
    assert "Demo workspace" in text
    assert "Level 0" in text
    assert "Level 1" in text
    assert "Level 2" in text
    assert "T001 ──▶ T002" in text
    assert "T001 ──▶ T003" in text
    assert "T002 ──▶ T003" in text
    assert "T004" in text
    assert "T001" in text and "T003" in text
    for status, style in (
        ("done", "pill_green"),
        ("in-progress", "pill_blue"),
        ("pending", "pill_gray"),
    ):
        assert any(
            status in span.text and span.style == style
            for line in lines
            for span in line
        )
    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=30,
            active_area="flow",
        )
    )
    assert "g workspaces" in screen


def test_graph_lines_narrow_fallback_is_indented_layered_list() -> None:
    data = data_for(
        ticket("T001"),
        ticket("T002", blocked_by=["T001"]),
        ticket("T003", blocked_by=["T001", "T002"]),
    )
    text = graph_text(data, width=40)
    assert "Ticket flow" in text
    assert "Level 0" in text
    assert "Level 1" in text
    assert "Level 2" in text
    assert "T001" in text and "T002" in text and "T003" in text
    assert "blocked by: T001" in text
    assert "blocked by: T001, T002" in text
    assert "──▶" not in text


def test_graph_lines_missing_reference_and_cycle_markers() -> None:
    missing = data_for(
        ticket("T001"),
        ticket("T002", blocked_by=["T001", "T999"]),
    )
    text = graph_text(missing)
    assert "T002 blocked by T999 (missing)" in text
    assert "T001 ──▶ T002" in text
    assert "T001 ──▶ T999" not in text

    cycle = data_for(
        ticket("T001", blocked_by=["T002"]),
        ticket("T002", blocked_by=["T001"]),
        ticket("T003"),
    )
    text = graph_text(cycle)
    assert "Cycle detected among: T001, T002" in text
    assert "T001" in text and "T002" in text and "T003" in text


def test_graph_lines_empty_tickets_and_error_display() -> None:
    empty = data_for()
    empty["workspaces"][0]["tickets"] = []
    empty["workspaces"][0]["features"] = []
    text = graph_text(empty)
    assert "No tickets in this workspace." in text

    with_error = graph_text(
        data_for(ticket("T001")),
        error="load \x1b[31mfailed\x07",
    )
    assert "Status error" in with_error
    assert "load  [31mfailed" in with_error
    assert "\x1b" not in with_error
    assert "\x07" not in with_error


def test_graph_lines_sanitizes_dynamic_ticket_text() -> None:
    data = data_for(
        ticket("T001", status="done", title="Title \x1b[31mred\x1b[0m", blocked_by=["\x07bad"]),
        ticket("T002", title="Second", blocked_by=["T001"]),
    )
    text = graph_text(data, width=100)
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "Title  [31mred [0m" in text
    assert "T001 blocked by  bad (missing)" in text


def test_rag_demo_like_sixteen_ticket_graph_is_complete_and_scrollable() -> None:
    tickets = [
        ticket("T001", status="done", title="Recipe ingestion"),
        ticket("T002", status="done", blocked_by=["T001"], title="Unit conversion"),
        ticket("T003", status="done", blocked_by=["T001"], title="Price snapshot"),
        ticket("T004", status="in-progress", blocked_by=["T002", "T003"], title="Scaled cost"),
        ticket("T005", status="pending", blocked_by=["T004"], title="Substitution rules"),
        ticket("T006", status="done", blocked_by=["T001"], title="Query parsing"),
        ticket("T007", status="pending", blocked_by=["T004", "T006"], title="Recommendation output"),
        ticket("T008", status="pending", blocked_by=["T005", "T007"], title="Budget refusal"),
        ticket("T009", status="done", title="Corpus chunking"),
        ticket("T010", status="done", blocked_by=["T009"], title="Hybrid retrieval"),
        ticket("T011", status="pending", blocked_by=["T010"], title="Method QA"),
        ticket("T012", status="pending", blocked_by=["T005", "T010"], title="Substitution QA"),
        ticket("T014", status="pending", blocked_by=["T008", "T011", "T012"], title="Query routing"),
        ticket("T015", status="pending", blocked_by=["T008", "T011", "T012", "T014"], title="Dual chain eval"),
        ticket("T016", status="pending", blocked_by=["T015"], title="Eval cost report"),
        ticket("T013", status="done", title="Extra data prep"),
    ]
    data = data_for(*tickets)
    lines = render.graph_lines(data, "demo", width=100)
    text = render.plain_text(lines)
    for number in range(1, 17):
        assert f"T{number:03d}" in text
    assert "T004 ──▶ T005" in text
    assert "T004 ──▶ T007" in text
    assert "T006 ──▶ T007" in text
    assert "T008 ──▶ T014" in text
    assert "T008 ──▶ T015" in text
    assert "T014 ──▶ T015" in text
    assert "T015 ──▶ T016" in text
    assert "Level" in text
    assert len(lines) > 20

    screen_top = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=20,
            active_area="flow",
            scroll=0,
        )
    )
    screen_later = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=20,
            active_area="flow",
            scroll=10,
        )
    )
    assert screen_top != screen_later
    flow_screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=40,
            active_area="flow",
        )
    )
    assert "Flow" in flow_screen
    assert "Ticket flow" not in flow_screen
    assert "g workspaces" in screen_top


def test_render_screen_single_view_footer_and_active_area() -> None:
    data = data_for(ticket("T001"), ticket("T002", blocked_by=["T001"]))
    workspaces = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=24,
            active_area="workspaces",
        )
    )
    flow = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=24,
            active_area="flow",
        )
    )
    assert "g flow" in workspaces
    assert "Features" in workspaces
    assert "Demo feature" in workspaces
    assert "g workspaces" in flow
    assert "Flow" in flow
    assert "Ticket flow" not in flow
    assert "Level 0" in flow
    screen_lines = workspaces.splitlines()
    assert screen_lines[0].startswith("╭") and screen_lines[-1].startswith("╰")
    assert "1 Overview" not in workspaces
    assert "2 Workspaces" not in workspaces
    assert any("/tmp/project" in line for line in screen_lines[:6])
