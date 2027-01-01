from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from sek.tui import app, metrics, render, state
from sek.tui.state import Session

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def stage(stage_id: str, status: str) -> dict:
    return {"id": stage_id, "status": status}


STAGES = [
    stage("requirement", "approved"),
    stage("code-plan", "verified"),
    stage("specs", "verified"),
    stage("tickets", "approved"),
    stage("final-check", "pending"),
]


def ticket(
    ticket_id: str,
    *,
    status: str = "pending",
    phase: str | None = None,
    **overrides,
) -> dict:
    data = {
        "id": ticket_id,
        "title": f"Ticket {ticket_id}",
        "feature": "F001",
        "status": status,
        "blocked_by": [],
        "acceptance": {"checked": 0, "total": 2},
        "issue": None,
    }
    if phase is not None:
        data["implementation"] = phase
    data.update(overrides)
    return data


def workspace(slug: str, **overrides) -> dict:
    data = {
        "slug": slug,
        "title": f"{slug.title()} requirement",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": list(STAGES),
        "features": [
            {
                "id": "F001",
                "title": "Feature one",
                "spec_ready": True,
                "tickets": ["T001", "T002", "T003"],
            }
        ],
        "tickets": [],
        "published": None,
        "updated_at": "2026-12-22T10:00:00Z",
    }
    data.update(overrides)
    return data


def implementation(verified: int = 0, total: int = 3, **overrides) -> dict:
    data = {
        "status": "in-progress",
        "verified": verified,
        "total": total,
        "problems": [],
        "awaiting_confirmation": False,
    }
    data.update(overrides)
    return data


def execution(**overrides) -> dict:
    data = {
        "started_at": "2026-12-22T11:00:00Z",
        "developing": [],
        "verifying": [],
        "retrying": [],
        "ready": [],
        "next": None,
        "failed": [],
        "blocked": [],
        "awaiting_confirmation": False,
        "recent_events": [],
        "events": [],
    }
    data.update(overrides)
    return data


def entry(ticket_id: str, phase: str, **overrides) -> dict:
    data = {
        "id": ticket_id,
        "title": f"Ticket {ticket_id}",
        "phase": phase,
        "attempts": 1,
    }
    data.update(overrides)
    return data


def payload(*workspaces: dict) -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": len(workspaces),
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            "attention": sum(1 for item in workspaces if item.get("attention")),
            "features": sum(len(item.get("features") or []) for item in workspaces),
            "tickets": sum(len(item.get("tickets") or []) for item in workspaces),
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def mixed_workspaces() -> list[dict]:
    active = workspace(
        "active",
        title="Active requirement",
        implementation=implementation(verified=1, total=3),
        tickets=[
            ticket("T003", status="in-progress", phase="verifying"),
            ticket("T004", status="in-progress", phase="in-progress"),
            ticket("T005", status="pending", phase="pending"),
        ],
        execution=execution(
            verifying=[
                entry(
                    "T003",
                    "verifying",
                    verification_started_at="2026-12-22T11:50:00Z",
                )
            ],
            developing=[
                entry("T004", "in-progress", started_at="2026-12-22T11:30:00Z")
            ],
            ready=["T005"],
            next="T005",
        ),
        updated_at="2026-12-22T10:00:00Z",
    )
    failed = workspace(
        "failed",
        title="Failed requirement",
        implementation=implementation(verified=0, total=2),
        tickets=[
            ticket("T001", status="in-progress", phase="failed"),
            ticket("T002", status="pending", phase="pending"),
        ],
        execution=execution(
            failed=[entry("T001", "failed")],
            next="T002",
        ),
        updated_at="2026-12-22T11:00:00Z",
    )
    blocked = workspace(
        "blocked",
        title="Blocked requirement",
        attention={
            "kind": "verification",
            "stage": "specs",
            "message": "Spec verification failed",
        },
        updated_at="2026-12-22T09:00:00Z",
    )
    approval = workspace(
        "approval",
        title="Approval requirement",
        attention={
            "kind": "approval",
            "stage": "tickets",
            "message": "Plan is ready for approval",
        },
        updated_at="2026-12-22T08:00:00Z",
    )
    confirm = workspace(
        "confirm",
        title="Confirm requirement",
        status="done",
        implementation=implementation(
            verified=3, total=3, status="completed", awaiting_confirmation=True
        ),
        execution=execution(awaiting_confirmation=True),
        updated_at="2026-12-22T07:00:00Z",
    )
    invalid = workspace(
        "invalid",
        title="Invalid requirement",
        status="invalid",
        attention={"kind": "invalid", "stage": None, "message": "broken workflow"},
        updated_at="2026-12-22T06:00:00Z",
    )
    done = workspace(
        "done",
        title="Done requirement",
        status="done",
        current_stage="done",
        implementation=implementation(verified=3, total=3, status="completed"),
        execution=execution(),
        updated_at="2026-12-22T05:00:00Z",
    )
    planning_done = workspace(
        "planning-done",
        title="Planning done requirement",
        status="done",
        current_stage="done",
        updated_at="2026-12-22T04:00:00Z",
    )
    return [done, invalid, planning_done, active, blocked, failed, confirm, approval]


def texts(lines: list[list[render.Span]]) -> list[str]:
    return [render.plain_text([line]) for line in lines]


def row_text(lines: list[list[render.Span]], slug: str) -> str:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in texts(lines):
        stripped = line.strip()
        if any(stripped.startswith(group) for group in metrics.SIDEBAR_GROUP_ORDER):
            if current:
                blocks.append(current)
                current = []
            continue
        if not stripped:
            if current:
                blocks.append(current)
                current = []
            continue
        current.append(line)
    if current:
        blocks.append(current)
    for block in blocks:
        if any(slug in line for line in block):
            return "\n".join(block)
    raise AssertionError(f"no portfolio row for {slug}")


def test_format_age_uses_compact_units_and_unknown() -> None:
    assert render.format_age("2026-12-22T11:59:15Z", NOW) == "45s ago"
    assert render.format_age("2026-12-22T11:55:00Z", NOW) == "5m ago"
    assert render.format_age("2026-12-22T10:00:00Z", NOW) == "2h ago"
    assert render.format_age("2026-12-19T12:00:00Z", NOW) == "3d ago"
    assert render.format_age(None, NOW) == "unknown"
    assert render.format_age("not-a-time", NOW) == "unknown"
    assert render.format_age("2026-12-22T12:05:00Z", NOW) == "0s ago"
    assert render.format_elapsed("2026-12-22T11:50:00Z", NOW) == "10m"
    assert render.format_elapsed(None, NOW) == "unknown"


def test_portfolio_orders_exceptions_before_healthy_and_renders_fields() -> None:
    data = payload(*mixed_workspaces())
    lines = render.portfolio_lines(data, "active", width=160, now=NOW)
    rendered = "\n".join(texts(lines))
    for expected in (
        "Portfolio",
        "Workspace / Title",
        "Progress",
        "Current",
        "Next",
        "Attention",
        "Age",
        "Active requirement",
        "1/3",
        "T003 verifying 10m",
        "T005",
        "2h ago",
        "failed",
        "T001 failed",
    ):
        assert expected in rendered

    order = [
        "invalid",
        "failed",
        "blocked",
        "approval",
        "confirm",
        "active",
        "done",
        "planning-done",
    ]
    expected_order = [item["slug"] for item in metrics.sidebar_workspaces(data)]
    assert expected_order == order
    row_lines = [
        next(
            index
            for index, line in enumerate(texts(lines))
            if line.strip().startswith(slug + " ")
        )
        for slug in expected_order
    ]
    assert row_lines == sorted(row_lines)

    active_row = row_text(lines, "active")
    assert "T003 verifying 10m" in active_row
    assert "T005" in active_row
    assert "2h ago" in active_row

    failed_row = row_text(lines, "failed")
    assert "T001 failed" in failed_row
    invalid_row = row_text(lines, "invalid")
    assert "broken workflow" in invalid_row


def test_portfolio_narrow_rows_stack_fields_without_overflow() -> None:
    data = payload(*mixed_workspaces())
    for width in (100, 70, 48, 30):
        text_rendered = render.plain_text(
            render.portfolio_lines(data, "active", width=width, now=NOW)
        )
        rendered_rows = "\n".join(
            texts(render.portfolio_lines(data, "active", width=width, now=NOW))
        )
        for expected in ("active", "failed", "blocked", "done"):
            assert expected in rendered_rows
        active_rows = row_text(
            render.portfolio_lines(data, "active", width=width, now=NOW), "active"
        )
        for expected in ("T003", "verifying", "10m", "T005", "2h ago", "1/3"):
            assert expected in active_rows
        if width == 100:
            for label in ("Progress", "Current", "Next", "Attention", "Age"):
                assert label in text_rendered
        for line in text_rendered.splitlines():
            assert render.display_width(line) <= width

    empty = render.portfolio_lines(payload(), None, width=80, now=NOW)
    assert "No planning workspaces in this project." in render.plain_text(empty)


def test_portfolio_and_sidebar_use_ticket_phases_without_execution_summary() -> None:
    data = payload(
        workspace(
            "phases",
            implementation=implementation(verified=0, total=2),
            tickets=[
                ticket(
                    "T001",
                    status="in-progress",
                    phase="verifying",
                    implementation_started_at="2026-12-22T11:30:00Z",
                    implementation_verification_started_at="2026-12-22T11:50:00Z",
                ),
                ticket("T002", status="pending", phase="pending"),
            ],
        )
    )
    portfolio = render.plain_text(
        render.portfolio_lines(data, "phases", width=160, now=NOW)
    )
    assert "T001 verifying 10m" in portfolio
    sidebar = render.plain_text(
        render.sidebar_lines(data, "phases", width=44, now=NOW)
    )
    assert "IN PROGRESS" in sidebar
    assert "Active" in sidebar
    assert "0%" in sidebar


def test_retrying_workspace_attention_grouping_and_sidebar_activity() -> None:
    retrying = workspace(
        "retrying",
        title="Retrying requirement",
        implementation=implementation(verified=0, total=2),
        tickets=[
            ticket(
                "T003",
                status="pending",
                phase="pending",
                implementation_attempts=1,
            ),
            ticket("T004", status="pending", phase="pending"),
        ],
        execution=execution(
            retrying=[entry("T003", "pending", attempts=1)],
            ready=["T004"],
            next="T004",
        ),
        updated_at="2026-12-22T11:00:00Z",
    )
    healthy = workspace(
        "healthy",
        title="Healthy requirement",
        implementation=implementation(verified=1, total=2),
        tickets=[
            ticket("T001", status="done", phase="verified"),
            ticket("T002", status="pending", phase="pending"),
        ],
        execution=execution(ready=["T002"], next="T002"),
        updated_at="2026-12-22T11:30:00Z",
    )
    data = payload(retrying, healthy)

    assert metrics.workspace_group(retrying, NOW) == "Needs attention"
    assert [item["slug"] for item in metrics.sidebar_workspaces(data, NOW)] == [
        "retrying",
        "healthy",
    ]

    wide = render.portfolio_lines(data, "retrying", width=160, now=NOW)
    assert "retry T003" in row_text(wide, "retrying")
    narrow = render.portfolio_lines(data, "retrying", width=80, now=NOW)
    assert "retry T003 (attempts 1)" in row_text(narrow, "retrying")

    sidebar = render.plain_text(
        render.sidebar_lines(data, "retrying", width=44, now=NOW)
    )
    assert "NEEDS ATTENTION" in sidebar
    sidebar_lines = sidebar.splitlines()
    retrying_index = next(
        index for index, line in enumerate(sidebar_lines) if "● retrying" in line
    )
    assert "Retrying" in sidebar_lines[retrying_index + 1]
    assert "0%" in sidebar_lines[retrying_index + 1]
    assert sidebar.index("retrying") < sidebar.index("healthy")

    malformed = workspace(
        "malformed",
        implementation=implementation(verified=0, total=1),
        execution=execution(
            retrying=[{"id": 42, "attempts": "bad"}, "not-an-entry"]
        ),
    )
    legacy = workspace(
        "legacy",
        implementation=implementation(verified=0, total=1),
    )
    assert metrics.workspace_group(malformed, NOW) == "In progress"
    assert metrics.workspace_group(legacy, NOW) == "In progress"
    malformed_data = payload(malformed, legacy)
    portfolio = render.plain_text(
        render.portfolio_lines(malformed_data, "malformed", width=160, now=NOW)
    )
    sidebar_text = render.plain_text(
        render.sidebar_lines(malformed_data, "malformed", width=44, now=NOW)
    )
    assert "retry" not in portfolio.lower()
    assert "retry" not in sidebar_text.lower()


def test_retrying_workspace_with_existing_attention_shows_both() -> None:
    combined = workspace(
        "combined",
        title="Combined requirement",
        attention={
            "kind": "approval",
            "stage": "tickets",
            "message": "Plan is ready for approval",
        },
        tickets=[
            ticket(
                "T003",
                status="pending",
                phase="pending",
                implementation_attempts=1,
            )
        ],
        execution=execution(retrying=[entry("T003", "pending", attempts=1)]),
    )
    malformed = workspace(
        "malformed-attention",
        title="Malformed attention requirement",
        attention={"kind": 42, "message": ["bad", "message"]},
        execution=execution(
            retrying=[{"id": "T005", "attempts": "bad"}],
        ),
    )
    combined_data = payload(combined)
    narrow = row_text(
        render.portfolio_lines(combined_data, "combined", width=80, now=NOW),
        "combined",
    )
    assert "Plan is ready for approval" in narrow
    assert "retry T003 (attempts 1)" in narrow

    for width in (120, 160):
        wide_lines = render.portfolio_lines(
            combined_data, "combined", width=width, now=NOW
        )
        wide_text = render.plain_text(wide_lines)
        if width == 160:
            wide = row_text(wide_lines, "combined")
            assert "Plan is ready for approval" in wide
            assert "retry T003" in wide
            assert "attempts 1" in wide
        else:
            assert "Plan is ready for approval" in wide_text
            assert "retry T003" in wide_text
            assert "attempts 1" in wide_text
        assert all(
            render.display_width(line) <= width
            for line in wide_text.splitlines()
        )
        screen = render.render_screen(
            combined_data,
            project="/tmp/project",
            selected_slug="combined",
            width=width,
            height=30,
            now=NOW,
        )
        assert len(screen) == 30
        assert all(
            render.display_width("".join(span.text for span in line)) == width
            for line in screen
        )

    malformed_data = payload(malformed)
    malformed_narrow = row_text(
        render.portfolio_lines(
            malformed_data, "malformed-attention", width=80, now=NOW
        ),
        "malformed-attention",
    )
    assert "retry T005" in malformed_narrow

    malformed_wide_lines = render.portfolio_lines(
        malformed_data, "malformed-attention", width=160, now=NOW
    )
    malformed_wide = row_text(malformed_wide_lines, "malformed-attention")
    assert "retry T005" in malformed_wide
    assert "['bad', 'message']" in malformed_wide
    assert all(
        render.display_width(line) <= 160
        for line in render.plain_text(malformed_wide_lines).splitlines()
    )
    detail_lines = [
        line
        for line in malformed_wide_lines
        if "retry T005" in "".join(span.text for span in line)
    ]
    assert detail_lines
    assert all(
        span.style == "selected"
        for line in detail_lines
        for span in line
        if span.text.strip()
    )


def test_portfolio_elapsed_ignores_updated_at_and_matches_run_no_invention() -> None:
    started = "2026-12-22T11:30:00Z"
    updated = "2026-12-22T11:50:00Z"
    verifying = workspace(
        "verifying-only",
        title="Verifying only",
        implementation=implementation(verified=0, total=1),
        tickets=[
            ticket(
                "T001",
                status="in-progress",
                phase="verifying",
                implementation_started_at=started,
                implementation_updated_at=updated,
            )
        ],
        execution=execution(
            verifying=[
                entry(
                    "T001",
                    "verifying",
                    started_at=started,
                    updated_at=updated,
                )
            ]
        ),
    )
    developing = workspace(
        "developing-only",
        title="Developing only",
        implementation=implementation(verified=0, total=1),
        tickets=[
            ticket(
                "T002",
                status="in-progress",
                phase="in-progress",
                implementation_updated_at=updated,
            )
        ],
        execution=execution(
            developing=[entry("T002", "in-progress", updated_at=updated)]
        ),
    )
    data = payload(verifying, developing)
    lines = render.portfolio_lines(data, "verifying-only", width=160, now=NOW)
    verifying_row = row_text(lines, "verifying-only")
    assert "T001 verifying unknown" in verifying_row
    for invented in ("T001 verifying 30m", "T001 verifying 10m"):
        assert invented not in verifying_row
    developing_row = row_text(lines, "developing-only")
    assert "T002 in-progress unknown" in developing_row
    for invented in ("T002 in-progress 10m", "T002 in-progress 30m"):
        assert invented not in developing_row

    for slug, ticket_id in (
        ("verifying-only", "T001"),
        ("developing-only", "T002"),
    ):
        run_text = render.plain_text(
            render.run_lines(data, slug, width=100, now=NOW)
        )
        assert ticket_id in run_text
        assert "start " not in run_text
        assert "elapsed" not in run_text


def test_portfolio_marks_selected_workspace_rows() -> None:
    data = payload(*mixed_workspaces())
    lines = render.portfolio_lines(data, "failed", width=140, now=NOW)
    selected = [
        line for line in lines if any(span.style == "selected" for span in line)
    ]
    assert selected
    assert all(span.style == "selected" for line in selected for span in line)
    assert any("failed" in span.text for line in selected for span in line)


def test_portfolio_attention_uses_short_message_or_impl_problem() -> None:
    problem = workspace(
        "problems",
        implementation=implementation(
            verified=0,
            total=1,
            status="unknown",
            problems=["implementation state unreadable: broken json"],
        ),
    )
    data = payload(problem)
    narrow = render.portfolio_lines(data, "problems", width=80, now=NOW)
    assert "implementation state unreadable" in render.plain_text(narrow)
    wide = render.portfolio_lines(data, "problems", width=160, now=NOW)
    assert "implementation" in render.plain_text(wide)


def test_header_shows_data_age_and_updated_timestamp() -> None:
    data = payload(*mixed_workspaces())
    line = render.header_line(
        data,
        "/tmp/project",
        width=160,
        loaded_at=datetime(2026, 12, 22, 11, 55, 0, tzinfo=timezone.utc),
        now=NOW,
    )
    rendered = render.plain_text([line])
    assert "◆ sek" in rendered
    assert "/tmp/project" in rendered
    assert "● live   updated 5m ago" in rendered
    missing = render.plain_text(
        [render.header_line(data, "/tmp/project", width=160, loaded_at=None, now=NOW)]
    )
    assert "● live   updated unknown" in missing


def test_kpi_strip_shows_execution_counts_and_drops_low_priority_blocks() -> None:
    data = payload(*mixed_workspaces())
    wide = render.plain_text(render.kpi_lines(data, 140))
    for label in (
        "Progress",
        "Developing",
        "Verifying",
        "Blocked",
        "Features",
        "Tickets",
    ):
        assert label in wide
    counts = metrics.execution_counts(data)
    assert counts == {
        "developing": 1,
        "verifying": 1,
        "failed": 1,
        "blocked": 0,
        "retrying": 0,
    }
    assert "Developing" in wide and "1" in wide

    narrow = render.plain_text(render.kpi_lines(data, 60))
    assert "Progress" in narrow
    assert "Tickets" not in narrow
    assert "Developing" in narrow

    minimal = render.plain_text(render.kpi_lines(data, 18))
    assert "Progress" in minimal
    assert "Features" not in minimal


def test_sidebar_shows_implementation_progress_and_urgent_activity() -> None:
    failed_next = workspace(
        "next-only",
        implementation=implementation(verified=0, total=2),
        tickets=[ticket("T009", status="pending", phase="pending")],
        execution=execution(next="T009", ready=["T009"]),
    )
    data = payload(*mixed_workspaces(), failed_next)
    lines = render.sidebar_lines(data, "active", width=44, now=NOW)
    rendered = "\n".join(texts(lines))
    sidebar_lines = texts(lines)

    def row_after(slug: str) -> str:
        index = next(i for i, line in enumerate(sidebar_lines) if f"● {slug}" in line)
        return sidebar_lines[index + 1]

    assert "Active" in row_after("active")
    assert "33%" in row_after("active")
    assert "Failed" in row_after("failed")
    assert "0%" in row_after("failed")
    assert "Active" in row_after("next-only")
    assert "0%" in row_after("next-only")
    assert "Awaiting" in row_after("confirm")
    assert "100%" in row_after("confirm")
    assert "Failed" in row_after("blocked")
    assert "80%" in row_after("blocked")
    assert "INVALID" in rendered and "NEEDS ATTENTION" in rendered


def test_sidebar_selection_order_matches_portfolio_display_order() -> None:
    data = payload(*mixed_workspaces())
    expected = [item["slug"] for item in metrics.sidebar_workspaces(data)]
    portfolio_lines = render.portfolio_lines(data, None, width=160, now=NOW)
    portfolio_rows = [
        next(
            index
            for index, line in enumerate(texts(portfolio_lines))
            if line.strip().startswith(slug + " ")
        )
        for slug in expected
    ]
    assert portfolio_rows == sorted(portfolio_rows)
    sidebar_lines = texts(render.sidebar_lines(data, None, width=44, now=NOW))
    sidebar_rows = [
        next(
            index
            for index, line in enumerate(sidebar_lines)
            if line.strip().startswith(f"● {slug}")
        )
        for slug in expected
    ]
    assert sidebar_rows == sorted(sidebar_rows)

    missing = render.portfolio_lines(
        payload(workspace("mystery", updated_at=None)),
        None,
        width=160,
        now=NOW,
    )
    assert "unknown" in render.plain_text(missing)

    session = Session(Path("/tmp/project"), lambda project: data)
    seen = [session.selected_slug]
    for _ in expected[1:]:
        session.move_vertical(1)
        seen.append(session.selected_slug)
    assert seen == expected


def test_session_view_keys_commands_cycling_and_scroll_reset(tmp_path: Path) -> None:
    assert state.AREAS == ("portfolio", "run", "plan", "timeline", "agents")
    assert [state.action_for_key(str(key)) for key in (1, 2, 3, 4)] == [
        "area-portfolio",
        "area-run",
        "area-plan",
        "area-timeline",
    ]
    assert state.action_for_key("5") == "area-agents"
    assert app._map_key(ord("1")) == "area-portfolio"
    assert app._map_key(ord("2")) == "area-run"
    assert app._map_key(ord("3")) == "area-plan"
    assert app._map_key(ord("4")) == "area-timeline"
    assert app._map_key(ord("5")) == "area-agents"

    data = payload(*mixed_workspaces())
    session = Session(tmp_path / "project", lambda project: data)
    assert session.active_area == "dashboard"
    for _ in range(5):
        session.scroll_by(1, 5)
        assert session.scroll == 5
        session.cycle_area(1)
        assert session.scroll == 0
    # Current area is the last one in the cycle (agents); forward wraps to portfolio.
    session.set_area("portfolio")
    session.scroll_by(1, 2)
    session.cycle_area(-1)
    assert session.active_area == "agents"
    assert session.scroll == 0

    for command, expected in (
        ("portfolio", "portfolio"),
        ("overview", "portfolio"),
        ("dashboard", "dashboard"),
        ("run", "run"),
        ("plan", "plan"),
        ("workspaces", "plan"),
        ("workspace", "plan"),
        ("tracking", "plan"),
        ("timeline", "timeline"),
        ("agents", "agents"),
    ):
        session.set_area("timeline")
        session.scroll = 30
        assert session.run_command(command) is True
        assert session.active_area == expected
        assert session.scroll == 0
        assert session.notice == ""

    session.set_area("plan")
    for removed in ("board", "kanban"):
        assert session.run_command(removed) is False
        assert session.active_area == "plan"
        assert "unknown command" in session.notice
    assert session.run_command("missing") is False
    assert session.active_area == "plan"
    assert "unknown command" in session.notice


def test_session_flow_toggle_is_separate_and_resets_scroll(tmp_path: Path) -> None:
    data = payload(*mixed_workspaces())
    session = Session(tmp_path / "project", lambda project: data)
    session.set_area("plan")
    session.scroll = 9
    session.toggle_flow()
    assert session.active_area == "flow"
    assert session.scroll == 0
    session.scroll = 7
    session.toggle_flow()
    assert session.active_area == "plan"
    assert session.scroll == 0
    # Number keys and cycling only visit the five main views.
    session.toggle_flow()
    session.set_area("run")
    assert session.active_area == "run"
    session.cycle_area(1)
    assert session.active_area == "plan"
    session.cycle_area(-1)
    assert session.active_area == "run"
    for expected in ("plan", "timeline", "agents", "portfolio", "run"):
        session.cycle_area(1)
        assert session.active_area == expected


def test_session_workspace_change_resets_scroll_and_open_goes_to_plan(
    tmp_path: Path,
) -> None:
    data = payload(*mixed_workspaces())
    session = Session(tmp_path / "project", lambda project: data)
    assert session.selected_slug == "invalid"
    session.scroll = 5
    session.move_vertical(1)
    assert session.selected_slug == "failed"
    assert session.scroll == 0
    session.scroll = 5
    session.move_vertical(1)
    assert session.selected_slug == "blocked"
    assert session.scroll == 0

    session.set_area("run")
    session.open_selection()
    assert session.active_area == "plan"
    session.set_area("timeline")
    session.open_selection()
    assert session.active_area == "plan"
    session.set_area("plan")
    session.open_selection()
    assert session.active_area == "plan"


def test_render_screen_defaults_to_portfolio_and_dispatches_all_views() -> None:
    data = payload(
        workspace(
            "alpha",
            title="Alpha requirement",
            tickets=[ticket("T001", status="done")],
        )
    )
    default = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="alpha",
            width=120,
            height=30,
            loaded_at=NOW,
            now=NOW,
        )
    )
    assert "▌ 1 Portfolio" in default
    assert "2 Run" in default
    assert "3 Plan" in default
    assert "4 Timeline" in default
    assert "Developing" in default
    assert "Workspace / Title" in default or "Alpha requirement" in default
    assert "Stages" not in default or "final-check" not in default

    markers = {
        "portfolio": "▌ 1 Portfolio",
        "run": "▌ 2 Run",
        "plan": "▌ 3 Plan",
        "timeline": "▌ 4 Timeline",
        "flow": "▌ Flow",
    }
    contents = {
        "portfolio": "Alpha requirement",
        "run": "In Progress",
        "plan": "Stages",
        "timeline": "No execution events recorded.",
        "flow": "Level 0",
    }
    for area, marker in markers.items():
        rendered = render.plain_text(
            render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=140,
                height=40,
                active_area=area,
                now=NOW,
            )
        )
        assert marker in rendered
        assert contents[area] in rendered
        for other, other_marker in markers.items():
            if other != area:
                assert other_marker not in rendered


def test_render_screen_header_uses_loaded_age_and_survives_tiny_sizes() -> None:
    data = payload(*mixed_workspaces())
    loaded = datetime(2026, 12, 22, 11, 55, 0, tzinfo=timezone.utc)
    screen = render.plain_text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="active",
            width=160,
            height=40,
            loaded_at=loaded,
            now=NOW,
        )
    )
    assert "● live   updated 5m ago" in screen
    assert "/tmp/project" in screen

    for width in (1, 2, 3, 4, 10, 20, 40, 70):
        for height in (1, 2, 3, 4, 6, 10, 24):
            for area in ("dashboard", "portfolio", "run", "plan", "timeline", "flow"):
                lines = render.render_screen(
                    data,
                    project="/tmp/project",
                    selected_slug="active",
                    width=width,
                    height=height,
                    active_area=area,
                    loaded_at=loaded,
                    now=NOW,
                )
                assert len(lines) == height
                assert all(
                    render.display_width("".join(span.text for span in line)) == width
                    for line in lines
                )


def test_sidebar_implementation_rows_safe_at_narrow_widths() -> None:
    data = payload(*mixed_workspaces())
    for width in range(1, 48):
        lines = render.sidebar_lines(data, "active", width=width, now=NOW)
        for line in lines:
            assert render.display_width("".join(span.text for span in line)) <= width
        if width >= 30:
            assert "33%" in render.plain_text(lines)


def test_portfolio_footer_help_and_enter_behavior_agree(tmp_path: Path) -> None:
    portfolio_footer = render.plain_text([render.footer_line("portfolio")])
    assert "Enter plan" not in portfolio_footer
    assert "Enter plan" in render.plain_text([render.footer_line("run")])
    assert "Enter plan" in render.plain_text([render.footer_line("timeline")])
    dashboard_footer = render.plain_text([render.footer_line("dashboard")])
    for hint in ("↑↓ workspace", "Tab focus", "j/k ticket", "? help", "q quit"):
        assert hint in dashboard_footer
    help_text = render.plain_text(render.help_lines())
    assert "open Plan from Run or Timeline" in help_text

    session = Session(tmp_path / "project", lambda project: payload(*mixed_workspaces()))
    assert session.active_area == "dashboard"
    session.open_selection()
    assert session.active_area == "dashboard"


def test_malformed_status_fields_do_not_crash_portfolio_sidebar_or_header() -> None:
    numeric = workspace(
        "numeric-malformed",
        implementation=implementation(verified=0, total=1),
    )
    textual = workspace(
        "text-malformed",
        implementation=implementation(verified=0, total=1),
    )
    data = payload(numeric, textual)
    numeric["stages"] = 7
    numeric["tickets"] = 7
    numeric["implementation"] = implementation(verified=0, total=1, problems=7)
    numeric["execution"] = execution(
        developing=5,
        verifying="T003",
        failed={"T001": True},
        ready="T002",
        next=42,
    )
    textual["stages"] = "stages"
    textual["tickets"] = "T001"
    textual["implementation"] = implementation(
        verified=0, total=1, problems="broken"
    )
    textual["execution"] = "invalid"
    textual["attention"] = "malformed attention"
    textual["updated_at"] = 12345

    assert metrics.workspace_group(numeric) == "In progress"
    assert metrics.workspace_group(textual) == "In progress"
    for width in (160, 80, 30):
        lines = render.portfolio_lines(data, "numeric-malformed", width=width, now=NOW)
        rendered = render.plain_text(lines)
        assert "numeric-malformed" in rendered
        assert "text-malformed" in rendered
        assert all(render.display_width(line) <= width for line in rendered.splitlines())

    sidebar = render.plain_text(
        render.sidebar_lines(data, "numeric-malformed", width=44, now=NOW)
    )
    assert "numeric-malformed" in sidebar
    assert "text-malformed" in sidebar

    header = render.plain_text(
        [
            render.header_line(
                data, "/tmp/project", width=160, loaded_at=NOW, now=NOW
            )
        ]
    )
    assert "/tmp/project" in header

    screen = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="numeric-malformed",
        width=120,
        height=30,
        loaded_at=NOW,
        now=NOW,
    )
    assert len(screen) == 30
    assert all(
        render.display_width("".join(span.text for span in line)) == 120
        for line in screen
    )


def stale_workspace(slug: str, phase: str, stamp: str, **extra) -> dict:
    return workspace(
        slug,
        title=f"{slug.title()} requirement",
        implementation=implementation(verified=0, total=1),
        tickets=[
            ticket(
                "T001",
                status="in-progress",
                phase=phase,
                implementation_updated_at=stamp,
            )
        ],
        **extra,
    )


def test_stale_classification_boundaries_and_phase_rules() -> None:
    boundary = "2026-12-22T11:50:00Z"
    just_inside = "2026-12-22T11:50:01Z"

    assert metrics.workspace_stale(
        stale_workspace("developing-boundary", "in-progress", boundary), NOW
    )
    assert metrics.workspace_stale(
        stale_workspace("verifying-boundary", "verifying", boundary), NOW
    )
    assert not metrics.workspace_stale(
        stale_workspace("developing-fresh", "in-progress", just_inside), NOW
    )
    assert not metrics.workspace_stale(
        stale_workspace("future", "in-progress", "2026-12-22T12:05:00Z"), NOW
    )
    for phase in ("pending", "verified", "failed", "blocked"):
        assert not metrics.workspace_stale(
            stale_workspace(f"not-{phase}", phase, boundary), NOW
        )
    legacy = workspace(
        "legacy",
        implementation=implementation(verified=0, total=1),
        tickets=[ticket("T001", status="in-progress", phase="in-progress")],
    )
    assert not metrics.workspace_stale(legacy, NOW)
    invalid = stale_workspace("invalid-time", "in-progress", "not-a-time")
    assert not metrics.workspace_stale(invalid, NOW)
    ready = workspace(
        "ready",
        implementation=implementation(verified=0, total=1),
        tickets=[
            ticket(
                "T001",
                status="pending",
                phase="pending",
                implementation_updated_at=boundary,
            )
        ],
        execution=execution(ready=["T001"], next="T001"),
    )
    assert not metrics.workspace_stale(ready, NOW)
    summary_only = workspace(
        "summary-only",
        implementation=implementation(verified=0, total=1),
        tickets=[ticket("T001", status="in-progress", phase="verifying")],
        execution=execution(
            verifying=[
                entry("T001", "verifying", updated_at=boundary),
            ]
        ),
    )
    assert metrics.workspace_stale(summary_only, NOW)
    assert metrics.stale_ticket_count(
        payload(
            stale_workspace("a", "in-progress", boundary),
            summary_only,
            stale_workspace("fresh", "verifying", just_inside),
            legacy,
            ready,
        ),
        NOW,
    ) == 2
    assert metrics.stale_ticket_count(payload(legacy), NOW) == 0


def test_portfolio_and_sidebar_mark_stale_active_tickets_and_kpi_count() -> None:
    stale = stale_workspace(
        "stale",
        "in-progress",
        "2026-12-22T11:40:00Z",
        updated_at="2026-12-22T11:55:00Z",
    )
    fresh = stale_workspace(
        "fresh",
        "verifying",
        "2026-12-22T11:55:00Z",
        updated_at="2026-12-22T11:56:00Z",
    )
    verified = stale_workspace(
        "verified",
        "verified",
        "2026-12-22T10:00:00Z",
        updated_at="2026-12-22T10:00:00Z",
    )
    pending = stale_workspace(
        "pending",
        "pending",
        "2026-12-22T10:00:00Z",
        updated_at="2026-12-22T10:00:00Z",
    )
    legacy = workspace(
        "legacy",
        implementation=implementation(verified=0, total=1),
        tickets=[ticket("T001", status="in-progress", phase="in-progress")],
    )
    data = payload(verified, pending, legacy, fresh, stale)

    assert metrics.workspace_group(stale, NOW) == "Needs attention"
    order = [item["slug"] for item in metrics.sidebar_workspaces(data, NOW)]
    assert order.index("stale") < order.index("fresh")

    wide = render.portfolio_lines(data, "stale", width=160, now=NOW)
    assert "stale" in row_text(wide, "stale")
    for slug in ("fresh", "verified", "pending", "legacy"):
        row = row_text(wide, slug)
        assert "stale" not in row, slug
    assert "T001" in row_text(wide, "stale")
    assert "5m ago" in row_text(wide, "stale")
    assert "unknown" in row_text(wide, "legacy")

    for width in (100, 70, 48, 30):
        narrow = render.portfolio_lines(data, "stale", width=width, now=NOW)
        assert "stale" in row_text(narrow, "stale")
        for slug in ("fresh", "verified", "pending", "legacy"):
            assert "stale" not in row_text(narrow, slug), (width, slug)
        for line in texts(narrow):
            assert render.display_width(line) <= width

    sidebar = render.sidebar_lines(data, "stale", width=44, now=NOW)
    sidebar_lines = texts(sidebar)
    sidebar_text = "\n".join(sidebar_lines)
    assert "NEEDS ATTENTION" in sidebar_text
    stale_index = next(i for i, line in enumerate(sidebar_lines) if "● stale" in line)
    assert "Stale" in sidebar_lines[stale_index + 1]
    fresh_index = next(i for i, line in enumerate(sidebar_lines) if "● fresh" in line)
    assert "Active" in sidebar_lines[fresh_index + 1]
    assert "stale" not in sidebar_lines[fresh_index].lower()
    for slug in ("verified", "pending", "legacy"):
        index = next(i for i, line in enumerate(sidebar_lines) if f"● {slug}" in line)
        assert "stale" not in "\n".join(sidebar_lines[index : index + 2]).lower()

    kpi = render.plain_text(render.kpi_lines(data, 140, now=NOW))
    assert "Blocked" in kpi
    assert "Stale" not in kpi
    assert metrics.stale_ticket_count(data, NOW) == 1
