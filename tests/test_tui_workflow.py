from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sek.tui import app, render, state, workflow
from sek.tui.state import Session

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def stage(
    stage_id: str,
    status: str,
    *,
    artifacts: list[str] | None = None,
    checks: list[str] | None = None,
    records: list[dict] | None = None,
    problems: list[str] | None = None,
    approval: dict | None = None,
    source: bool | None = None,
    verification_failed: bool = False,
    stale: bool = False,
) -> dict:
    data = {
        "id": stage_id,
        "gate": "approval" if stage_id in ("requirement", "tickets", "final-check") else "verify",
        "recorded": status,
        "status": status,
        "approval": approval,
        "artifacts": list(artifacts or []),
        "checks": list(checks or []),
        "verification": {
            "records": list(records or []),
            "problems": list(problems or []),
        },
        "verification_failed": verification_failed,
        "stale": stale,
    }
    if source is not None:
        data["source"] = source
    return data


def ticket(
    ticket_id: str,
    *,
    phase: str | None = None,
    status: str = "pending",
    attempts: int = 0,
    blocked_by: list[str] | None = None,
) -> dict:
    data = {
        "id": ticket_id,
        "title": f"Ticket {ticket_id}",
        "scope": "",
        "feature": "F001",
        "status": status,
        "blocked_by": list(blocked_by or []),
        "acceptance": {"checked": 0, "total": 2},
        "issue": None,
    }
    if phase is not None:
        data["implementation"] = phase
        data["implementation_attempts"] = attempts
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
            stage(
                "requirement",
                "approved",
                artifacts=["requirement-brief.md"],
                records=[{"path": "metadata/verification/requirement.md", "verdict": "pass"}],
                approval={"ids": ["A001"], "approved_at": "2026-12-22T10:00:00Z", "problems": []},
                source=True,
            ),
            stage(
                "code-plan",
                "verified",
                artifacts=["code-plan.md"],
                records=[{"path": "metadata/verification/code-plan.md", "verdict": "pass"}],
            ),
            stage(
                "specs",
                "verified",
                artifacts=["specs/F001-a.md", "specs/F002-b.md"],
                records=[
                    {"path": "metadata/verification/specs/F001.md", "verdict": "pass"},
                    {"path": "metadata/verification/specs/F002.md", "verdict": "pass"},
                ],
            ),
            stage(
                "tickets",
                "approved",
                artifacts=["tickets/T001-a.md", "tickets/T002-b.md"],
                records=[
                    {"path": "metadata/verification/tickets/F001.md", "verdict": "pass"},
                    {"path": "metadata/verification/tickets/F002.md", "verdict": "pass"},
                ],
                approval={"ids": ["A003"], "approved_at": "2026-12-22T10:30:00Z", "problems": []},
            ),
            stage("final-check", "pending"),
        ],
        "features": [],
        "tickets": [
            ticket("T001", phase="in-progress", status="in-progress"),
            ticket("T002", phase="verifying", status="in-progress"),
            ticket("T003", phase="verified", status="done"),
            ticket("T004", phase="pending"),
        ],
        "implementation": {
            "status": "in-progress",
            "verified": 1,
            "total": 4,
            "problems": [],
            "awaiting_confirmation": False,
        },
        "execution": {
            "developing": [],
            "verifying": [],
            "retrying": [],
            "failed": [],
            "blocked": [],
            "ready": ["T004"],
            "next": "T004",
            "awaiting_confirmation": False,
            "events": [],
        },
        "published": None,
        "updated_at": "2026-12-22T11:00:00Z",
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
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def text(lines: list[list[render.Span]]) -> str:
    return render.plain_text(lines)


def test_stage_statuses_cover_all_seven_nodes() -> None:
    ws = workspace()
    statuses = workflow.stage_statuses(ws)
    assert list(statuses) == list(workflow.STAGES)
    assert statuses == {
        "requirement": "approved",
        "code-plan": "verified",
        "specs": "verified",
        "tickets": "approved",
        "final-check": "pending",
        "implement": "in-progress",
        "verify": "in-progress",
    }
    assert workflow.current_stage(ws) == "final-check"
    lines = render.dashboard_lines(
        payload(ws), "alpha", selected_stage="specs", width=110, now=NOW
    )
    rendered = text(lines)
    for label in workflow.STAGE_LABELS.values():
        assert label in rendered
    assert "SPECS" in rendered
    assert "╭" in rendered and "╰" in rendered
    selected = [
        span for line in lines for span in line if span.style == "selected"
    ]
    assert any("Specs" in span.text for span in selected)
    assert "verify 2/2" in rendered
    assert "写 specs (2)" in rendered


def test_requirement_and_code_plan_subflows_reflect_stage_data() -> None:
    stages = {
        item["id"]: item
        for item in workspace()["stages"]
    }
    requirement = workflow.flow_for(workspace(), "requirement")
    assert [step.label for step in requirement.steps] == [
        "抓取来源",
        "写 brief",
        "checks",
        "独立 verify",
        "审批",
    ]
    assert [step.status for step in requirement.steps] == [
        "verified",
        "verified",
        "verified",
        "verified",
        "approved",
    ]
    plan = workflow.flow_for(workspace(), "code-plan")
    assert [step.label for step in plan.steps] == [
        "读 brief",
        "写 plan",
        "checks",
        "verify",
    ]
    assert all(step.status == "verified" for step in plan.steps)

    fresh = workspace(
        stages=[
            stage(
                "requirement",
                "pending",
                checks=["missing requirement-brief.md"],
                source=False,
            ),
            stage("code-plan", "pending"),
        ]
    )
    fresh_requirement = workflow.flow_for(fresh, "requirement")
    assert all(step.status == "pending" for step in fresh_requirement.steps)
    fresh_plan = workflow.flow_for(fresh, "code-plan")
    assert all(step.status == "pending" for step in fresh_plan.steps)

    awaiting = workspace(
        stages=[
            stage(
                "requirement",
                "awaiting-approval",
                artifacts=["requirement-brief.md"],
                records=[{"path": "r.md", "verdict": "pass"}],
                source=True,
            )
        ]
    )
    awaiting_flow = workflow.flow_for(awaiting, "requirement")
    assert [step.status for step in awaiting_flow.steps] == [
        "verified",
        "verified",
        "verified",
        "verified",
        "awaiting-approval",
    ]

    stale = workspace(
        stages=[
            stage(
                "requirement",
                "needs-attention",
                artifacts=["requirement-brief.md"],
                records=[{"path": "r.md", "verdict": "pass"}],
                problems=["input hash mismatch"],
                stale=True,
                source=True,
            )
        ]
    )
    stale_flow = workflow.flow_for(stale, "requirement")
    assert stale_flow.steps[3].status == "needs-attention"
    assert stale_flow.steps[4].status == "needs-attention"
    assert stages["requirement"]["source"] is True


def test_specs_tickets_and_final_check_subflows_show_counts_and_approvals() -> None:
    specs = workflow.flow_for(workspace(), "specs")
    assert specs.steps[1].label == "写 specs (2)"
    assert specs.steps[3].label == "verify 2/2"
    assert all(step.status == "verified" for step in specs.steps)

    tickets = workflow.flow_for(workspace(), "tickets")
    assert tickets.steps[1].label == "写 tickets (2)"
    assert tickets.steps[3].label == "verify 2/2"
    assert tickets.steps[4].label == "Plan 审批"
    assert tickets.steps[4].status == "approved"

    partial = workspace(
        stages=[
            stage("code-plan", "verified"),
            stage("specs", "verified"),
            stage(
                "tickets",
                "needs-attention",
                artifacts=["tickets/T001-a.md"],
                records=[
                    {"path": "a.md", "verdict": "pass"},
                    {"path": "b.md", "verdict": "fail"},
                ],
                verification_failed=True,
            ),
        ]
    )
    partial_flow = workflow.flow_for(partial, "tickets")
    assert partial_flow.steps[3].label == "verify 1/2"
    assert partial_flow.steps[3].status == "needs-attention"
    assert partial_flow.steps[4].status == "needs-attention"

    done = workspace(
        stages=[
            stage("requirement", "approved", artifacts=["requirement-brief.md"], source=True),
            stage("code-plan", "verified", artifacts=["code-plan.md"]),
            stage("specs", "verified", artifacts=["specs/F001-a.md"]),
            stage("tickets", "approved", artifacts=["tickets/T001-a.md"]),
            stage(
                "final-check",
                "approved",
                artifacts=["reports/consistency-report.md"],
                approval={"ids": ["A004"], "approved_at": "x", "problems": []},
            ),
        ]
    )
    final_flow = workflow.flow_for(done, "final-check")
    assert [step.label for step in final_flow.steps] == [
        "清单/新鲜度",
        "reviewers",
        "写 report",
        "Report 审批",
    ]
    assert all(step.status in ("verified", "approved") for step in final_flow.steps)
    pending_flow = workflow.flow_for(workspace(), "final-check")
    assert all(step.status == "pending" for step in pending_flow.steps)


def test_implement_subflow_counts_and_branches() -> None:
    ws = workspace(
        tickets=[
            ticket("T001", phase="pending"),
            ticket("T002", phase="pending", attempts=1),
            ticket("T003", phase="in-progress", status="in-progress"),
            ticket("T004", phase="verifying", status="in-progress"),
            ticket("T005", phase="verified", status="done"),
            ticket("T006", phase="failed", status="in-progress"),
            ticket("T007", phase="blocked", status="pending"),
        ],
        execution={
            "developing": [],
            "verifying": [],
            "retrying": [{"id": "T002", "phase": "pending", "attempts": 1}],
            "failed": [{"id": "T006", "phase": "failed", "attempts": 1}],
            "blocked": [{"id": "T007", "phase": "blocked", "attempts": 0}],
            "ready": ["T001"],
            "next": "T001",
            "awaiting_confirmation": False,
            "events": [],
        },
        implementation={
            "status": "failed",
            "verified": 1,
            "total": 7,
            "problems": [],
            "awaiting_confirmation": False,
        },
    )
    counts = workflow.implementation_counts(ws)
    assert counts == {
        "pending": 1,
        "developing": 1,
        "verifying": 1,
        "verified": 1,
        "retrying": 1,
        "failed": 1,
        "blocked": 1,
    }
    flow = workflow.flow_for(ws, "implement")
    assert [step.label for step in flow.steps] == [
        "Pending 1",
        "Developing 1",
        "Verifying 1",
        "Verified 1",
    ]
    assert flow.steps[1].status == "in-progress"
    assert flow.steps[2].status == "in-progress"
    assert flow.steps[3].status == "in-progress"
    assert [branch.label for branch in flow.branches] == ["blocked", "fail/retry"]
    assert flow.branches[0].steps[0].label == "Blocked 1"
    assert flow.branches[0].steps[0].status == "needs-attention"
    assert [step.label for step in flow.branches[1].steps] == ["Retry 1", "Failed 1"]
    assert flow.branches[1].steps[0].status == "awaiting-approval"
    assert flow.branches[1].steps[1].status == "needs-attention"
    assert workflow.stage_statuses(ws)["implement"] == "needs-attention"

    planning_only = workspace(implementation=None, tickets=[ticket("T001"), ticket("T002")])
    plan_counts = workflow.implementation_counts(planning_only)
    assert plan_counts["pending"] == 2
    assert sum(plan_counts.values()) == 2
    assert workflow.stage_statuses(planning_only)["implement"] == "pending"
    assert workflow.stage_statuses(planning_only)["verify"] == "pending"
    plan_flow = workflow.flow_for(planning_only, "implement")
    assert plan_flow.steps[0].label == "Pending 2"
    assert plan_flow.steps[0].status == "pending"
    assert all(step.status == "pending" for step in plan_flow.branches[0].steps)


def test_verify_subflow_states_for_awaiting_completed_and_failed() -> None:
    verified_tickets = [
        ticket("T001", phase="verified", status="done"),
        ticket("T002", phase="verified", status="done"),
    ]
    awaiting = workspace(
        status="done",
        tickets=verified_tickets,
        implementation={
            "status": "in-progress",
            "verified": 2,
            "total": 2,
            "problems": [],
            "awaiting_confirmation": True,
        },
        execution={"awaiting_confirmation": True},
    )
    awaiting_flow = workflow.flow_for(awaiting, "verify")
    assert [step.label for step in awaiting_flow.steps] == [
        "Ticket verifying 0",
        "Ticket verified 2",
        "Final integration verify",
        "Implementation report",
        "User confirmation (awaiting)",
    ]
    assert [step.status for step in awaiting_flow.steps] == [
        "verified",
        "verified",
        "verified",
        "verified",
        "awaiting-approval",
    ]
    assert workflow.stage_statuses(awaiting)["verify"] == "awaiting-approval"
    assert workflow.stage_statuses(awaiting)["implement"] == "approved"

    completed = workspace(
        status="done",
        tickets=verified_tickets,
        implementation={
            "status": "completed",
            "verified": 2,
            "total": 2,
            "problems": [],
            "awaiting_confirmation": False,
        },
    )
    completed_flow = workflow.flow_for(completed, "verify")
    assert completed_flow.steps[-1].label == "User confirmation (confirmed)"
    assert all(step.status == "verified" for step in completed_flow.steps)
    assert workflow.stage_statuses(completed)["verify"] == "approved"
    assert workflow.stage_statuses(completed)["implement"] == "approved"

    failed = workspace(
        tickets=[
            ticket("T001", phase="verified", status="done"),
            ticket("T002", phase="failed", status="in-progress"),
        ],
        implementation={
            "status": "failed",
            "verified": 1,
            "total": 2,
            "problems": [],
            "awaiting_confirmation": False,
        },
    )
    failed_flow = workflow.flow_for(failed, "verify")
    assert failed_flow.branches[0].label == "fail"
    assert failed_flow.branches[0].steps[0].label == "Ticket failed 1"
    assert failed_flow.branches[0].steps[0].status == "needs-attention"
    assert workflow.stage_statuses(failed)["verify"] == "needs-attention"


def test_dashboard_workflow_flow_stays_bounded_at_narrow_widths() -> None:
    data = payload(workspace())
    for stage_id in workflow.STAGES:
        rendered = text(
            render.dashboard_lines(
                data, "alpha", selected_stage=stage_id, width=90, now=NOW
            )
        )
        assert workflow.STAGE_LABELS[stage_id].upper() in rendered
        assert "╭" in rendered and "╰" in rendered
        assert "─▶" in rendered or "├─" in rendered or "└─" in rendered
    for width in range(1, 70):
        for stage_id in workflow.STAGES:
            lines = render.dashboard_lines(
                data, "alpha", selected_stage=stage_id, width=width, now=NOW
            )
            for line in lines:
                assert render.display_width(render.plain_text([line])) <= width

    empty = render.plain_text(render.dashboard_lines(payload(), None, width=80))
    assert "No planning workspaces in this project." in empty
    missing = render.plain_text(
        render.dashboard_lines(payload(workspace()), None, width=80)
    )
    assert "Select a workspace." in missing
    errored = render.plain_text(
        render.dashboard_lines(
            data, "alpha", error="load \x1b[31mfailed\x07", width=80
        )
    )
    assert "\x1b" not in errored
    assert "Status error" in errored


def test_dashboard_renders_stage_flow_inside_screen_and_survives_tiny_sizes() -> None:
    data = payload(workspace())
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        active_area="dashboard",
        selected_stage="implement",
        width=140,
        height=40,
        loaded_at=NOW,
        now=NOW,
    )
    rendered = text(lines)
    assert "IMPLEMENT" in rendered
    assert "fail/retry" in rendered
    assert "h/l stage" in rendered
    assert "1 Portfolio" not in rendered
    assert "● live   updated 0s ago" in rendered
    assert "TICKETS" in rendered

    for width in (1, 2, 3, 4, 10, 20, 40, 70, 100):
        for height in (1, 2, 3, 4, 6, 10, 24):
            for stage_id in ("requirement", "implement", "verify"):
                screen = render.render_screen(
                    data,
                    project="/tmp/project",
                    selected_slug="alpha",
                    active_area="dashboard",
                    selected_stage=stage_id,
                    width=width,
                    height=height,
                    loaded_at=NOW,
                    now=NOW,
                )
                assert len(screen) == height
                assert all(
                    render.display_width("".join(span.text for span in line))
                    == width
                    for line in screen
                )


def test_session_dashboard_stage_navigation_and_commands(tmp_path: Path) -> None:
    alpha = workspace("alpha", updated_at="2026-12-22T11:00:00Z")
    beta = workspace(
        "beta",
        updated_at="2026-12-22T10:00:00Z",
        stages=[
            stage("requirement", "pending"),
            stage("code-plan", "pending"),
            stage("specs", "pending"),
            stage("tickets", "pending"),
            stage("final-check", "pending"),
        ],
        implementation=None,
        tickets=[],
    )
    data = payload(alpha, beta)
    session = Session(tmp_path / "project", lambda project: data)
    assert session.active_area == "dashboard"
    assert session.selected_stage == workflow.current_stage(alpha)
    assert session.selected_stage == "final-check"
    assert app._map_key(ord("w")) is None
    assert state.action_for_key("w") is None

    session.move_horizontal(1)
    assert session.selected_stage == "implement"
    session.move_horizontal(10)
    assert session.selected_stage == "verify"
    session.move_horizontal(-10)
    assert session.selected_stage == "requirement"
    session.move_vertical(1)
    assert session.selected_slug == "beta"
    assert session.selected_stage == "requirement"
    session.move_horizontal(1)
    assert session.selected_stage == "code-plan"
    session.move_vertical(-1)
    assert session.selected_slug == "alpha"
    assert session.selected_stage == "final-check"

    session.toggle_focus()
    assert session.focus == "tickets"
    session.move_vertical(1)
    assert session.selected_slug == "alpha"
    assert session.selected_stage == "final-check"
    session.toggle_focus()
    assert session.focus == "workspace"

    assert session.run_command("workflow") is False
    assert "unknown command" in session.notice
    session.scroll = 5
    assert session.run_command("dashboard") is True
    assert session.active_area == "dashboard"
    assert session.scroll == 0

    session.toggle_flow()
    assert session.active_area == "flow"
    session.toggle_flow()
    assert session.active_area == "dashboard"

    session.set_area("run")
    assert session.active_area == "run"
    session.move_horizontal(1)
    assert session.board_selection()[0] == 1


def test_dashboard_footer_and_help() -> None:
    footer = render.plain_text([render.footer_line("dashboard")])
    for expected in (
        "↑↓ workspace",
        "Tab focus",
        "h/l stage",
        "j/k ticket",
        "? help",
        "q quit",
    ):
        assert expected in footer
    help_text = render.plain_text(render.help_lines())
    assert "select dashboard stage" in help_text
    assert "toggle Workflow view" not in help_text
    assert ":workflow" not in help_text
    assert "move across run lanes or select dashboard stage" in help_text
