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
    written_by: str | None = None,
    checked_by: str | None = None,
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
    if written_by is not None:
        data["written_by"] = written_by
    if checked_by is not None:
        data["checked_by"] = checked_by
    return data


def ticket(
    ticket_id: str,
    *,
    phase: str | None = None,
    status: str = "pending",
    attempts: int = 0,
    blocked_by: list[str] | None = None,
    implemented_by: str | None = None,
    verified_by: str | None = None,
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
    if implemented_by is not None:
        data["implemented_by"] = implemented_by
    if verified_by is not None:
        data["verified_by"] = verified_by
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
        "features": [
            {
                "id": "F001",
                "title": "Retries",
                "spec_ready": True,
                "tickets": ["T001", "T002", "T003", "T004"],
            }
        ],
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
    lines = render.dashboard_lines(payload(ws), "alpha", width=110, now=NOW)
    rendered = text(lines)
    for label in workflow.STAGE_LABELS.values():
        assert label in rendered
    assert "╭─" in rendered and "╰" in rendered
    assert rendered.count("▼") == 6
    assert "F001" in rendered and "Retries" in rendered
    assert "T001" in rendered and "Ticket T001" in rendered


def test_requirement_and_code_plan_subflows_reflect_stage_data() -> None:
    stages = {
        item["id"]: item
        for item in workspace()["stages"]
    }
    requirement = workflow.flow_for(workspace(), "requirement")
    assert [step.label for step in requirement.steps] == [
        "Collect source",
        "Write brief",
        "Checks",
        "Verify",
        "Approve",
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
        "Read brief",
        "Write plan",
        "Checks",
        "Verify",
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


def test_feature_ticket_and_final_check_nodes_reflect_workspace_data() -> None:
    ws = workspace()
    features = workflow.feature_nodes(ws)
    assert [step.label for step in features] == ["F001 Retries"]
    assert features[0].status == "verified"

    tickets = workflow.ticket_nodes(ws)
    assert [step.label for step in tickets] == [
        "T001 Ticket T001",
        "T002 Ticket T002",
        "T003 Ticket T003",
        "T004 Ticket T004",
    ]
    statuses = {step.label: step.status for step in tickets}
    assert statuses["T001 Ticket T001"] == "in-progress"
    assert statuses["T002 Ticket T002"] == "in-progress"
    assert statuses["T003 Ticket T003"] == "verified"
    assert statuses["T004 Ticket T004"] == "pending"

    partial = workspace(
        features=[
            {"id": "F001", "title": "Passing", "spec_ready": True, "tickets": []},
            {"id": "F002", "title": "Failing", "spec_ready": True, "tickets": []},
            {"id": "F003", "title": "Missing", "spec_ready": False, "tickets": []},
        ],
        stages=[
            stage(
                "specs",
                "needs-attention",
                artifacts=["specs/F001-a.md", "specs/F002-b.md"],
                records=[
                    {"path": "metadata/verification/specs/F001.md", "verdict": "pass"},
                    {"path": "metadata/verification/specs/F002.md", "verdict": "fail"},
                ],
                verification_failed=True,
            )
        ],
    )
    feature_statuses = {
        step.label: step.status for step in workflow.feature_nodes(partial)
    }
    assert feature_statuses == {
        "F001 Passing": "verified",
        "F002 Failing": "needs-attention",
        "F003 Missing": "pending",
    }

    stale = workspace(
        features=[{"id": "F001", "title": "Retries", "spec_ready": True, "tickets": []}],
        stages=[
            stage(
                "specs",
                "needs-attention",
                artifacts=["specs/F001-a.md"],
                records=[
                    {"path": "metadata/verification/specs/F001.md", "verdict": "pass"}
                ],
                stale=True,
            )
        ],
    )
    assert workflow.feature_nodes(stale)[0].status == "needs-attention"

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
        "Inventory",
        "Reviewers",
        "Write report",
        "Approve",
    ]
    assert all(step.status in ("verified", "approved") for step in final_flow.steps)
    pending_flow = workflow.flow_for(workspace(), "final-check")
    assert all(step.status == "pending" for step in pending_flow.steps)


def test_implement_rows_expand_each_ticket_state_chain() -> None:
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
    rows = {row.ticket_id: row.steps for row in workflow.implement_rows(ws)}
    assert list(rows) == [
        "T001",
        "T002",
        "T003",
        "T004",
        "T005",
        "T006",
        "T007",
    ]
    assert [(step.label, step.status) for step in rows["T001"]] == [
        ("Pending", "pending"),
        ("Developing", "pending"),
        ("Verifying", "pending"),
        ("Verified", "pending"),
    ]
    assert rows["T002"][0].label == "Retry"
    assert rows["T002"][0].status == "awaiting-approval"
    assert [step.status for step in rows["T003"]] == [
        "verified",
        "in-progress",
        "pending",
        "pending",
    ]
    assert [step.status for step in rows["T004"]] == [
        "verified",
        "verified",
        "in-progress",
        "pending",
    ]
    assert all(step.status == "verified" for step in rows["T005"])
    assert rows["T006"][-1].label == "Failed"
    assert rows["T006"][-1].status == "needs-attention"
    assert rows["T007"][-1].label == "Blocked"
    assert rows["T007"][-1].status == "needs-attention"
    assert workflow.stage_statuses(ws)["implement"] == "needs-attention"

    planning_only = workspace(
        implementation=None, tickets=[ticket("T001"), ticket("T002")]
    )
    plan_counts = workflow.implementation_counts(planning_only)
    assert plan_counts["pending"] == 2
    assert sum(plan_counts.values()) == 2
    assert workflow.stage_statuses(planning_only)["implement"] == "pending"
    assert workflow.stage_statuses(planning_only)["verify"] == "pending"
    plan_rows = workflow.implement_rows(planning_only)
    assert len(plan_rows) == 2
    for row in plan_rows:
        steps = row.steps
        assert [step.label for step in steps] == [
            "Pending",
            "Developing",
            "Verifying",
            "Verified",
        ]
        assert all(step.status == "pending" for step in steps)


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
    awaiting_results, awaiting_final = workflow.verify_sections(awaiting)
    assert [step.label for step in awaiting_results] == [
        "T001 Verified",
        "T002 Verified",
    ]
    assert all(step.status == "verified" for step in awaiting_results)
    assert [step.label for step in awaiting_final] == [
        "Final verify",
        "Report",
        "Confirm",
    ]
    assert [step.status for step in awaiting_final] == [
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
    completed_results, completed_final = workflow.verify_sections(completed)
    assert all(step.status == "verified" for step in completed_results)
    assert all(step.status == "verified" for step in completed_final)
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
    failed_results, _ = workflow.verify_sections(failed)
    assert [step.label for step in failed_results] == [
        "T001 Verified",
        "T002 Failed",
    ]
    assert failed_results[1].status == "needs-attention"
    assert workflow.stage_statuses(failed)["verify"] == "needs-attention"


def test_dashboard_workflow_flow_stays_bounded_at_narrow_widths() -> None:
    data = payload(workspace())
    rendered = text(render.dashboard_lines(data, "alpha", width=90, now=NOW))
    for stage_id in workflow.STAGES:
        assert workflow.STAGE_LABELS[stage_id] in rendered
    assert "╭─" in rendered and "╰" in rendered
    assert "─▶" in rendered
    for width in range(1, 70):
        lines = render.dashboard_lines(data, "alpha", width=width, now=NOW)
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


def test_dashboard_renders_chained_flows_and_survives_tiny_sizes() -> None:
    data = payload(workspace())
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        active_area="dashboard",
        width=140,
        height=180,
        scroll=1,
        loaded_at=NOW,
        now=NOW,
    )
    rendered = text(lines)
    for label in workflow.STAGE_LABELS.values():
        assert label in rendered
    assert "Pending" in rendered and "Developing" in rendered
    assert "PgUp/PgDn scroll" in rendered
    assert "1 Portfolio" not in rendered
    assert "当前阻塞" in rendered
    assert "TICKETS" in rendered

    for width in (1, 2, 3, 4, 10, 20, 40, 70, 100):
        for height in (1, 2, 3, 4, 6, 10, 24):
            screen = render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                active_area="dashboard",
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


def test_session_dashboard_navigation_and_commands(tmp_path: Path) -> None:
    alpha = workspace("alpha", updated_at="2026-12-22T11:00:00Z")
    beta = workspace(
        "beta",
        updated_at="2026-12-22T10:00:00Z",
        implementation=None,
        tickets=[],
    )
    data = payload(alpha, beta)
    session = Session(tmp_path / "project", lambda project: data)
    assert session.active_area == "dashboard"
    assert app._map_key(ord("w")) is None
    assert state.action_for_key("w") is None
    assert session.selected_stage is None

    session.move_horizontal(1)
    assert session.selected_stage == "verify"
    assert session.selected_slug == "alpha"
    session.move_vertical(1)
    assert session.selected_slug == "beta"
    assert session.selected_stage is None
    session.move_vertical(-1)
    assert session.selected_slug == "alpha"

    session.toggle_focus()
    assert session.focus == "tickets"
    session.move_vertical(1)
    assert session.selected_slug == "alpha"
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
        "j/k ticket",
        "PgUp/PgDn scroll",
        "? help",
        "q quit",
    ):
        assert expected in footer
    help_text = render.plain_text(render.help_lines())
    assert "browse workflow stages" in help_text
    assert "toggle Workflow view" not in help_text
    assert ":workflow" not in help_text
    assert "move across run lanes" in help_text


def test_workflow_shows_implementer_and_verifier_agents() -> None:
    ws = workspace(
        tickets=[
            ticket(
                "T001",
                phase="verified",
                status="done",
                implemented_by="build / model-a",
                verified_by="verify / model-b",
            ),
            ticket("T002", phase="pending"),
        ]
    )
    rows = {row.ticket_id: row for row in workflow.implement_rows(ws)}
    assert rows["T001"].implemented_by == "build / model-a"
    assert rows["T001"].verified_by == "verify / model-b"
    assert rows["T002"].implemented_by == ""
    results, _ = workflow.verify_sections(ws)
    assert results[0].by == "verify / model-b"
    assert results[1].by == ""

    rendered = text(
        render.dashboard_lines(payload(ws), ws["slug"], width=120, now=NOW)
    )
    assert "by build / model-a" in rendered
    assert "verified by verify / model-b" in rendered
    assert "by unknown" in rendered
    assert "verified by: T001 verify / model-b · T002 unknown" in rendered


def test_workflow_shows_actors_for_every_stage() -> None:
    ws = workspace(
        stages=[
            stage(
                "requirement",
                "approved",
                artifacts=["requirement-brief.md"],
                records=[
                    {
                        "path": "metadata/verification/requirement.md",
                        "verdict": "pass",
                        "verifier": "verify / model-b",
                    }
                ],
                written_by="build / model-a",
                checked_by="verify / model-b",
            ),
            stage(
                "code-plan",
                "verified",
                artifacts=["code-plan.md"],
                records=[
                    {
                        "path": "metadata/verification/code-plan.md",
                        "verdict": "pass",
                        "verifier": "verify / model-b",
                    }
                ],
            ),
            stage("specs", "verified"),
            stage("tickets", "approved"),
            stage("final-check", "pending"),
        ],
        tickets=[
            ticket(
                "T001",
                phase="verified",
                status="done",
                implemented_by="build / model-a",
                verified_by="verify / model-b",
            )
        ],
    )
    actors = workflow.stage_actors(ws)
    assert actors["requirement"] == ("build / model-a", "verify / model-b")
    assert actors["code-plan"] == ("", "verify / model-b")
    assert actors["final-check"] == ("", "")
    assert actors["implement"] == ("build / model-a", "verify / model-b")
    assert actors["verify"] == ("build / model-a", "verify / model-b")
    rendered = text(
        render.dashboard_lines(payload(ws), ws["slug"], width=120, now=NOW)
    )
    assert "Session links: unlinked" in rendered
    linked = dict(payload(ws), links=[{"workspace": ws["slug"], "ticket": "T01",
                                       "role": "verifier", "state": "Idle", "session": "test-id"}])
    for area in ("dashboard", "flow"):
        view = text(render.view_body_lines(linked, ws["slug"], area=area, width=120, now=NOW))
        assert "T01 verifier / Idle / test-id" in view
    assert "written by build / model-a · checked by verify / model-b" in rendered
    assert "written by unknown · checked by unknown" in rendered


def test_checked_plan_does_not_prove_implementation_or_verification() -> None:
    ws = workspace(implementation=None, tickets=[ticket("T001", status="done")])
    assert workflow.ticket_nodes(ws)[0].status == "verified"
    assert all(step.status == "pending" for step in workflow.implement_rows(ws)[0].steps)
    assert workflow.verify_sections(ws)[0][0].label == "T001 Pending"

    ws["implementation"] = {"status": "unknown", "problems": ["unreadable"]}
    ws["tickets"][0]["implementation"] = "unknown"
    assert workflow.ticket_nodes(ws)[0].status == "needs-attention"
    assert workflow.implement_rows(ws)[0].steps[0].label == "Unknown"
    assert workflow.verify_sections(ws)[0][0].label == "T001 Unknown"
