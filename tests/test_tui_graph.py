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
    assert "g back" in screen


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
    assert "load  [31mfailed" not in with_error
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
    assert "g back" in screen_top


def test_render_screen_single_view_footer_and_active_area() -> None:
    data = data_for(ticket("T001"), ticket("T002", blocked_by=["T001"]))
    plan = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=120,
            height=24,
            active_area="plan",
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
    assert "g flow" in plan
    assert "Features" in plan
    assert "Demo feature" in plan
    assert "g back" in flow
    assert "Flow" in flow
    assert "Ticket flow" not in flow
    assert "Level 0" in flow
    screen_lines = plan.splitlines()
    assert screen_lines[0].startswith("╭") and screen_lines[-1].startswith("╰")
    assert "1 Overview" not in plan
    assert "2 Workspaces" not in plan
    assert any("/tmp/project" in line for line in screen_lines[:6])


def flow_execution_data() -> dict:
    def impl_ticket(
        ticket_id: str,
        phase: str,
        *,
        title: str,
        status: str = "pending",
        blocked_by: list[str] | None = None,
        attempts: int = 0,
        commit: str | None = None,
    ) -> dict:
        item = ticket(
            ticket_id,
            status=status,
            blocked_by=blocked_by,
            title=title,
        )
        item["implementation"] = phase
        item["implementation_attempts"] = attempts
        if commit:
            item["implementation_commit"] = commit
        return item

    tickets = [
        impl_ticket(
            "T001",
            "in-progress",
            title="Developing ticket",
            status="in-progress",
            attempts=1,
            commit="abcdef123456",
        ),
        impl_ticket(
            "T002",
            "verifying",
            title="Verifying ticket",
            status="in-progress",
            attempts=1,
        ),
        impl_ticket("T003", "pending", title="Next ready ticket"),
        impl_ticket("T004", "pending", title="Later ready ticket"),
        impl_ticket(
            "T005",
            "pending",
            title="Waiting ticket",
            blocked_by=["T002"],
        ),
        impl_ticket("T006", "pending", title="Retry ticket", attempts=2),
        impl_ticket(
            "T007",
            "failed",
            title="Failed ticket",
            attempts=1,
            commit="deadbeefcafe",
        ),
        impl_ticket("T008", "blocked", title="Blocked ticket"),
        impl_ticket(
            "T009",
            "verified",
            title="Verified ticket",
            status="done",
            commit="0123456789ab",
        ),
    ]
    execution = {
        "started_at": "2026-12-22T11:00:00Z",
        "developing": [
            {
                "id": "T001",
                "title": "Developing ticket",
                "phase": "in-progress",
                "attempts": 1,
                "commit": "abcdef123456",
            }
        ],
        "verifying": [
            {
                "id": "T002",
                "title": "Verifying ticket",
                "phase": "verifying",
                "attempts": 1,
            }
        ],
        "retrying": [
            {
                "id": "T006",
                "title": "Retry ticket",
                "phase": "pending",
                "attempts": 2,
            }
        ],
        "ready": ["T003", "T004"],
        "next": "T003",
        "failed": [
            {
                "id": "T007",
                "title": "Failed ticket",
                "phase": "failed",
                "attempts": 1,
                "commit": "deadbeefcafe",
            }
        ],
        "blocked": [
            {
                "id": "T008",
                "title": "Blocked ticket",
                "phase": "blocked",
                "attempts": 0,
            }
        ],
        "awaiting_confirmation": False,
        "recent_events": [],
        "events": [],
    }
    return data_for(
        *tickets,
        implementation={
            "status": "in-progress",
            "verified": 1,
            "total": 9,
            "problems": [],
            "awaiting_confirmation": False,
        },
        execution=execution,
    )


FLOW_ROLE_STYLES = {
    "now": "blue",
    "verifying": "blue",
    "next": "green",
    "ready": "green",
    "waiting": "yellow",
    "retry": "yellow",
    "verified": "green",
    "failed": "red",
    "blocked": "yellow",
}


def test_graph_lines_execution_roles_wide_and_narrow() -> None:
    data = flow_execution_data()
    for width in (120, 50):
        lines = render.graph_lines(data, "demo", width=width)
        text = render.plain_text(lines)
        for role, style in FLOW_ROLE_STYLES.items():
            matches = [
                span
                for line in lines
                for span in line
                if span.text == role and span.style == style
            ]
            assert matches, f"missing {role} marker at width {width}"
        for phase in (
            " in-progress ",
            " verifying ",
            " pending ",
            " failed ",
            " blocked ",
            " verified ",
        ):
            assert phase in text
        assert any(
            span.text == " verifying " and span.style == "pill_blue"
            for line in lines
            for span in line
        )
        for expected in ("T001", "T009", "commit abcdef12", "commit deadbeef"):
            assert expected in text
        if width == 50:
            for ticket_id, role in (
                ("T001", "now"),
                ("T002", "verifying"),
                ("T003", "next"),
                ("T004", "ready"),
                ("T005", "waiting"),
                ("T006", "retry"),
                ("T007", "failed"),
                ("T008", "blocked"),
                ("T009", "verified"),
            ):
                line = next(
                    row for row in lines if any(span.text == ticket_id for span in row)
                )
                assert any(
                    span.text == role and span.style == FLOW_ROLE_STYLES[role]
                    for span in line
                )
    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="demo",
            width=140,
            height=50,
            active_area="flow",
        )
    )
    for role in FLOW_ROLE_STYLES:
        assert role in screen
    assert "▌ Flow" in screen
    assert "g back" in screen


def test_graph_lines_planning_only_keeps_status_without_roles() -> None:
    data = data_for(
        ticket("T001", status="done", title="Done ticket"),
        ticket("T002", status="in-progress", title="Active ticket"),
        ticket("T003", status="pending", title="Pending ticket"),
    )
    role_words = set(FLOW_ROLE_STYLES) | {"pending"}
    for width in (100, 50):
        lines = render.graph_lines(data, "demo", width=width)
        assert not any(
            span.text in role_words for line in lines for span in line
        )
        text = render.plain_text(lines)
        for expected in (
            " done ",
            " in-progress ",
            " pending ",
            "T001",
            "T002",
            "T003",
        ):
            assert expected in text
    wide = render.graph_lines(data, "demo", width=100)
    for status, style in (
        ("done", "pill_green"),
        ("in-progress", "pill_blue"),
        ("pending", "pill_gray"),
    ):
        assert any(
            f" {status} " == span.text and span.style == style
            for line in wide
            for span in line
        )


def test_graph_lines_execution_markers_survive_missing_references_and_cycles() -> None:
    tickets = [
        {
            **ticket("T001", title="Waiting ticket", blocked_by=["T999"]),
            "implementation": "pending",
            "implementation_attempts": 0,
        },
        {
            **ticket("T002", title="Developing ticket", blocked_by=["T003"]),
            "implementation": "in-progress",
            "implementation_attempts": 1,
        },
        {
            **ticket("T003", title="Verifying ticket", blocked_by=["T002"]),
            "implementation": "verifying",
            "implementation_attempts": 1,
        },
    ]
    execution = {
        "started_at": "2026-12-22T11:00:00Z",
        "developing": [
            {
                "id": "T002",
                "title": "Developing ticket",
                "phase": "in-progress",
                "attempts": 1,
            }
        ],
        "verifying": [
            {
                "id": "T003",
                "title": "Verifying ticket",
                "phase": "verifying",
                "attempts": 1,
            }
        ],
        "retrying": [],
        "ready": [],
        "next": None,
        "failed": [],
        "blocked": [],
        "awaiting_confirmation": False,
        "recent_events": [],
        "events": [],
    }
    data = data_for(
        *tickets,
        implementation={
            "status": "in-progress",
            "verified": 0,
            "total": 3,
            "problems": [],
            "awaiting_confirmation": False,
        },
        execution=execution,
    )
    lines = render.graph_lines(data, "demo", width=100)
    text = render.plain_text(lines)
    assert "T001 blocked by T999 (missing)" in text
    assert "Cycle detected among: T002, T003" in text
    for role, style in (
        ("waiting", "yellow"),
        ("now", "blue"),
        ("verifying", "blue"),
    ):
        assert any(
            span.text == role and span.style == style
            for line in lines
            for span in line
        )
    assert "T001" in text and "T002" in text and "T003" in text


def test_flow_tiny_and_narrow_terminals_never_overflow() -> None:
    empty_execution = flow_execution_data()
    empty_execution["workspaces"][0]["tickets"] = []
    empty_execution["workspaces"][0]["features"] = []
    missing_workspace = flow_execution_data()
    cases = [
        (flow_execution_data(), "demo"),
        (data_for(ticket("T001")), "demo"),
        (empty_execution, "demo"),
        (flow_execution_data(), "missing"),
        ({"schema": 1, "project": "/tmp/project", "workspaces": []}, None),
    ]
    for data, slug in cases:
        for width in (1, 2, 3, 4, 10, 20, 40, 59, 60, 100, 140):
            for height in (1, 2, 3, 4, 6, 10, 24):
                lines = render.render_screen(
                    data,
                    project="/tmp/project",
                    selected_slug=slug,
                    width=width,
                    height=height,
                    active_area="flow",
                )
                assert len(lines) == height
                for line in lines:
                    assert (
                        render.display_width("".join(span.text for span in line))
                        == width
                    )
    empty_text = render.plain_text(
        render.graph_lines(empty_execution, "demo", width=80)
    )
    assert "No tickets in this workspace." in empty_text
    missing_text = render.plain_text(
        render.graph_lines(missing_workspace, "missing", width=80)
    )
    assert "Select a workspace." in missing_text
    no_workspaces = render.plain_text(
        render.graph_lines(
            {"schema": 1, "project": "/tmp/project", "workspaces": []},
            None,
            width=80,
        )
    )
    assert "No planning workspaces in this project." in no_workspaces
