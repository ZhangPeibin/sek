from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sek.tui import app, metrics, render, state
from sek.tui.state import Session

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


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


def execution_entry(ticket_id: str, phase: str, **overrides) -> dict:
    data = {
        "id": ticket_id,
        "title": f"Ticket {ticket_id}",
        "phase": phase,
        "attempts": 0,
    }
    data.update(overrides)
    return data


def implementation(verified: int, total: int) -> dict:
    return {
        "status": "in-progress",
        "verified": verified,
        "total": total,
        "problems": [],
        "awaiting_confirmation": False,
    }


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


def timeline_event(event_type: str, timestamp: str, **overrides) -> dict:
    data = {"type": event_type, "timestamp": timestamp}
    data.update(overrides)
    return data


def implementation_ticket(
    ticket_id: str,
    phase: str,
    *,
    title: str = "",
    status: str = "pending",
    **overrides,
) -> dict:
    data = ticket(
        ticket_id,
        status=status,
        title=title or f"Ticket {ticket_id}",
    )
    data["implementation"] = phase
    data.update(overrides)
    return data


def run_workspace(*, ticket_overrides: dict | None = None) -> dict:
    tickets = {
        "T001": ticket("T001", status="in-progress", title="Developing ticket"),
        "T002": ticket("T002", status="in-progress", title="Verifying ticket"),
        "T003": ticket("T003", status="pending", title="Next ready ticket"),
        "T004": ticket("T004", status="pending", title="Later ready ticket"),
        "T005": ticket(
            "T005",
            status="pending",
            title="Waiting ticket",
            blocked_by=["T002"],
        ),
        "T006": ticket("T006", status="pending", title="Retry ticket"),
        "T007": ticket("T007", status="pending", title="Failed ticket"),
        "T008": ticket("T008", status="pending", title="Blocked ticket"),
        "T009": ticket("T009", status="done", title="Verified ticket"),
    }
    for ticket_id, ticket_data in tickets.items():
        if ticket_id == "T009":
            ticket_data["implementation"] = "verified"
        elif ticket_id == "T001":
            ticket_data["implementation"] = "in-progress"
        elif ticket_id == "T002":
            ticket_data["implementation"] = "verifying"
        elif ticket_id == "T007":
            ticket_data["implementation"] = "failed"
        elif ticket_id == "T008":
            ticket_data["implementation"] = "blocked"
        else:
            ticket_data["implementation"] = "pending"
    if ticket_overrides:
        tickets.update(ticket_overrides)
    execution = {
        "started_at": "2026-12-22T11:00:00Z",
        "developing": [
            execution_entry(
                "T001",
                "in-progress",
                attempts=2,
                commit="abcdef123456",
                started_at="2026-12-22T11:30:00Z",
            )
        ],
        "verifying": [
            execution_entry(
                "T002",
                "verifying",
                attempts=1,
                verification_started_at="2026-12-22T11:50:00Z",
            )
        ],
        "retrying": [
            execution_entry("T006", "pending", attempts=1),
        ],
        "ready": ["T003", "T004"],
        "next": "T003",
        "failed": [
            execution_entry(
                "T007",
                "failed",
                attempts=2,
                commit="deadbeefcafe",
            )
        ],
        "blocked": [execution_entry("T008", "blocked", attempts=1)],
        "awaiting_confirmation": False,
        "recent_events": [],
        "events": [],
    }
    return workspace(
        "run",
        title="Run requirement",
        implementation={
            "status": "in-progress",
            "verified": 1,
            "total": 9,
            "problems": [],
            "awaiting_confirmation": False,
        },
        execution=execution,
        features=[],
        tickets=list(tickets.values()),
    )


def lane_text_segments(lines: list[list[render.Span]], labels: list[str]) -> dict[str, str]:
    rendered = [render.plain_text([line]) for line in lines]
    positions: dict[str, int] = {}
    for label in labels:
        positions[label] = next(
            index
            for index, line in enumerate(rendered)
            if line.strip().startswith("╭─") and label in line
        )
    ordered = sorted(positions.items(), key=lambda item: item[1])
    segments: dict[str, str] = {}
    for index, (label, start) in enumerate(ordered):
        end = ordered[index + 1][1] if index + 1 < len(ordered) else len(rendered)
        segments[label] = "\n".join(rendered[start:end])
    return segments


def test_metrics_stage_and_overall_progress() -> None:
    ws = workspace()
    assert metrics.stage_counts(ws) == (3, 5)
    assert metrics.workspace_percent(ws) == 60
    assert metrics.overall_percent(payload(ws)) == 60
    done = workspace(status="done", stages=[])
    assert metrics.workspace_percent(done) == 100
    assert metrics.overall_percent(payload()) == 0
    assert metrics.overall_percent({}) == 0


def test_metrics_ticket_counts_acceptance_and_run_lanes() -> None:
    ws = workspace()
    assert metrics.ticket_counts(ws) == {"total": 3, "pending": 1, "in-progress": 1, "done": 1}
    assert metrics.acceptance_percent(ws["tickets"][1]) == 25
    assert metrics.acceptance_percent({"acceptance": {"checked": 5, "total": 2}}) == 100
    assert metrics.acceptance_percent({"acceptance": None}) is None
    assert metrics.acceptance_percent({"acceptance": {"checked": 0, "total": 0}}) is None
    lanes = metrics.run_lanes(
        workspace(
            tickets=[
                ticket("T001", status="done"),
                ticket("T002", status="blocked"),
                ticket("T003", status="done"),
                ticket("T004", status="in-progress"),
                ticket("T005", status="pending"),
            ]
        )
    )
    assert [(lane, label, [card["id"] for card in cards]) for lane, label, cards in lanes] == [
        ("in-progress", "In Progress", ["T004"]),
        ("verifying", "Verifying", []),
        ("ready", "Ready", ["T005"]),
        ("failed", "Failed / Retry", []),
        ("blocked", "Blocked", ["T002"]),
        ("verified", "Verified", ["T001", "T003"]),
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


def test_run_renders_lanes_membership_next_ready_and_waiting() -> None:
    ws = run_workspace()
    data = payload(ws)
    lanes = metrics.run_lanes(ws)
    assert [label for _, label, _ in lanes] == [
        "In Progress",
        "Verifying",
        "Ready",
        "Failed / Retry",
        "Blocked",
        "Verified",
    ]
    membership = {
        lane: [(card["id"], card["role"]) for card in cards]
        for lane, _, cards in lanes
    }
    assert membership == {
        "in-progress": [("T001", "in-progress")],
        "verifying": [("T002", "verifying")],
        "ready": [
            ("T003", "next"),
            ("T004", "ready"),
            ("T005", "waiting"),
        ],
        "failed": [
            ("T006", "retry"),
            ("T007", "failed"),
        ],
        "blocked": [("T008", "blocked")],
        "verified": [("T009", "verified")],
    }
    lines = render.run_lines(data, "run", width=100, now=NOW)
    rendered = text(lines)
    assert all(render.display_width(line) <= 100 for line in rendered.splitlines())
    labels = [
        "In Progress",
        "Verifying",
        "Ready",
        "Failed / Retry",
        "Blocked",
        "Verified",
    ]
    segments = lane_text_segments(lines, labels)
    positions = [rendered.index(label) for label in labels]
    assert positions == sorted(positions)
    expected_cards = {
        "In Progress": ("T001", "Developing ticket", "in-progress"),
        "Verifying": ("T002", "Verifying ticket", "verifying"),
        "Ready": (
            "T003",
            "Next ready ticket",
            "▶ next",
            "T004",
            "Later ready ticket",
            "○ ready",
            "T005",
            "Waiting ticket",
            "… waiting",
            "T002",
        ),
        "Failed / Retry": (
            "T006",
            "Retry ticket",
            "↻ retry",
            "T007",
            "Failed ticket",
            "✗ failed",
            "attempts",
        ),
        "Blocked": ("T008", "Blocked ticket", "! blocked"),
        "Verified": ("T009", "Verified ticket", "✓ verified"),
    }
    for label, expected in expected_cards.items():
        for marker in expected:
            assert marker in segments[label]
    for other in ("T001", "T002", "T006", "T007", "T008"):
        if other not in expected_cards["Ready"]:
            assert other not in segments["Ready"]

    wide = render.run_lines(data, "run", width=150, now=NOW)
    wide_text = text(wide)
    assert all(label in wide_text for label in labels)
    assert all(render.display_width(line) <= 150 for line in wide_text.splitlines())


def test_run_cards_show_timing_attempts_commit_and_legacy_omits_timing() -> None:
    ws = run_workspace()
    rendered = text(render.run_lines(payload(ws), "run", width=100, now=NOW))
    for expected in (
        "start 11:30",
        "elapsed 30m",
        "start 11:50",
        "elapsed 10m",
        "attempts 2",
        "attempts 1",
        "commit abcdef12",
        "commit deadbeef",
    ):
        assert expected in rendered
    assert "abcdef123456" not in rendered
    assert "deadbeefcafe" not in rendered

    legacy = workspace(
        "legacy",
        title="Legacy requirement",
        features=[],
        tickets=[
            ticket("T001", status="done", title="Legacy done"),
            ticket("T002", status="in-progress", title="Legacy active"),
            ticket("T003", status="pending", title="Legacy pending"),
        ],
    )
    legacy_text = text(
        render.run_lines(payload(legacy), "legacy", width=100, now=NOW)
    )
    for expected in (
        "In Progress",
        "Verifying",
        "Ready",
        "Failed / Retry",
        "Blocked",
        "Verified",
        "T001",
        "T002",
        "T003",
    ):
        assert expected in legacy_text
    for absent in ("elapsed", "start ", "attempts", "commit"):
        assert absent not in legacy_text

    malformed = run_workspace(
        ticket_overrides={
            "T001": ticket("T001", status="in-progress", title="Malformed timing"),
        }
    )
    malformed["execution"]["developing"][0]["started_at"] = "not-a-time"
    malformed["tickets"][0]["implementation_started_at"] = "also-bad"
    malformed_lines = render.run_lines(
        payload(malformed), "run", width=100, now=NOW
    )
    malformed_segments = lane_text_segments(
        malformed_lines,
        ["In Progress", "Verifying", "Ready", "Failed / Retry", "Blocked", "Verified"],
    )
    assert "elapsed" not in malformed_segments["In Progress"]
    assert "start " not in malformed_segments["In Progress"]
    assert "T001" in malformed_segments["In Progress"]


def test_run_cards_show_timing_for_finished_and_active_tickets() -> None:
    ws = workspace(
        "timing",
        title="Timing requirement",
        implementation=implementation(verified=1, total=7),
        features=[],
        tickets=[
            implementation_ticket(
                "T001",
                "verified",
                status="done",
                title="Verified timed",
                implementation_started_at="2026-12-22T09:00:00Z",
                implementation_finished_at="2026-12-22T09:45:00Z",
            ),
            implementation_ticket("T002", "failed", title="Failed timed"),
            implementation_ticket(
                "T003", "in-progress", title="Developing timed"
            ),
            implementation_ticket("T004", "verifying", title="Verifying timed"),
            implementation_ticket("T005", "pending", title="Retry timed"),
            implementation_ticket("T006", "blocked", title="Blocked timed"),
            implementation_ticket("T007", "pending", title="Ready timed"),
        ],
        execution=execution(
            developing=[
                execution_entry(
                    "T003",
                    "in-progress",
                    started_at="2026-12-22T11:30:00Z",
                    finished_at="2026-12-22T11:35:00Z",
                )
            ],
            verifying=[
                execution_entry(
                    "T004",
                    "verifying",
                    started_at="2026-12-22T08:00:00Z",
                    verification_started_at="2026-12-22T11:50:00Z",
                    finished_at="2026-12-22T11:55:00Z",
                )
            ],
            retrying=[execution_entry("T005", "pending", attempts=1)],
            failed=[
                execution_entry(
                    "T002",
                    "failed",
                    attempts=1,
                    started_at="2026-12-22T10:00:00Z",
                    finished_at="2026-12-22T10:30:00Z",
                )
            ],
            blocked=[execution_entry("T006", "blocked", attempts=1)],
            ready=["T007"],
            next="T007",
        ),
    )
    lines = render.run_lines(payload(ws), "timing", width=100, now=NOW)
    segments = lane_text_segments(
        lines,
        [
            "In Progress",
            "Verifying",
            "Ready",
            "Failed / Retry",
            "Blocked",
            "Verified",
        ],
    )
    active = segments["In Progress"]
    assert "start 11:30" in active
    assert "elapsed 30m" in active
    assert "5m" not in active

    verifying = segments["Verifying"]
    assert "start 11:50" in verifying
    assert "elapsed 10m" in verifying
    assert "4h" not in verifying

    failed = segments["Failed / Retry"]
    assert "T002" in failed and "T005" in failed
    assert "start 10:00" in failed
    assert "elapsed 30m" in failed
    assert "2h" not in failed
    assert failed.count("start ") == 1
    assert failed.count("elapsed ") == 1

    verified = segments["Verified"]
    assert "T001" in verified
    assert "start 09:00" in verified
    assert "elapsed 45m" in verified
    assert "3h" not in verified
    assert verified.count("start ") == 1
    assert verified.count("elapsed ") == 1

    for label in ("Ready", "Blocked"):
        assert "start " not in segments[label]
        assert "elapsed" not in segments[label]


def test_run_retry_card_omits_timing_even_when_recorded() -> None:
    ws = workspace(
        "retry-timing",
        title="Retry timing requirement",
        implementation=implementation(verified=0, total=1),
        features=[],
        tickets=[
            implementation_ticket(
                "T001",
                "pending",
                title="Retry ticket",
                implementation_started_at="2026-12-22T09:00:00Z",
                implementation_verification_started_at="2026-12-22T09:10:00Z",
                implementation_finished_at="2026-12-22T09:45:00Z",
            )
        ],
        execution=execution(
            retrying=[
                execution_entry(
                    "T001",
                    "pending",
                    attempts=2,
                    started_at="2026-12-22T09:00:00Z",
                    verification_started_at="2026-12-22T09:10:00Z",
                    finished_at="2026-12-22T09:45:00Z",
                )
            ]
        ),
    )
    rendered = render.plain_text(
        render.run_lines(payload(ws), "retry-timing", width=100, now=NOW)
    )
    assert "T001" in rendered
    assert "retry" in rendered
    assert "start " not in rendered
    assert "elapsed" not in rendered


def test_run_cards_treat_malformed_timing_as_absent() -> None:
    ws = workspace(
        "bad-times",
        title="Malformed timing requirement",
        implementation=implementation(verified=1, total=3),
        features=[],
        tickets=[
            implementation_ticket(
                "T001",
                "verified",
                status="done",
                title="Verified bad finish",
                implementation_started_at="2026-12-22T09:00:00Z",
                implementation_finished_at="not-a-time",
            ),
            implementation_ticket(
                "T002",
                "failed",
                title="Failed bad time",
                implementation_started_at="not-a-time",
                implementation_finished_at="2026-12-22T10:30:00Z",
            ),
            implementation_ticket(
                "T003", "verifying", title="Verifying bad time"
            ),
        ],
        execution=execution(
            verifying=[
                execution_entry(
                    "T003",
                    "verifying",
                    verification_started_at="not-a-time",
                )
            ],
            failed=[
                execution_entry(
                    "T002",
                    "failed",
                    started_at="not-a-time",
                    finished_at="2026-12-22T10:30:00Z",
                )
            ],
        ),
    )
    lines = render.run_lines(payload(ws), "bad-times", width=100, now=NOW)
    segments = lane_text_segments(
        lines,
        [
            "In Progress",
            "Verifying",
            "Ready",
            "Failed / Retry",
            "Blocked",
            "Verified",
        ],
    )
    assert "T001" in segments["Verified"]
    assert "start 09:00" in segments["Verified"]
    assert "elapsed" not in segments["Verified"]
    assert "T002" in segments["Failed / Retry"]
    assert "start " not in segments["Failed / Retry"]
    assert "elapsed" not in segments["Failed / Retry"]
    assert "T003" in segments["Verifying"]
    assert "start " not in segments["Verifying"]
    assert "elapsed" not in segments["Verifying"]


def test_run_empty_narrow_and_missing_workspace() -> None:
    data = payload(run_workspace())
    narrow = text(render.run_lines(data, "run", width=60, now=NOW))
    for label in ("In Progress", "Verifying", "Ready", "Failed / Retry", "Blocked", "Verified"):
        assert label in narrow
    assert "(none)" not in narrow
    empty_lanes = text(
        render.run_lines(
            payload(workspace("empty", tickets=[], features=[])),
            "empty",
            width=80,
        )
    )
    assert "No tickets in this workspace." in empty_lanes
    missing = text(render.run_lines(data, "missing", width=80))
    assert "Select a workspace." in missing
    no_ws = text(render.run_lines(payload(), None, width=80))
    assert "No planning workspaces in this project." in no_ws

    all_verified = workspace(
        "verified",
        tickets=[ticket("T001", status="done"), ticket("T002", status="done")],
        features=[],
    )
    verified_lines = render.run_lines(payload(all_verified), "verified", width=80)
    segments = lane_text_segments(
        verified_lines,
        ["In Progress", "Verifying", "Ready", "Failed / Retry", "Blocked", "Verified"],
    )
    for label in ("In Progress", "Verifying", "Ready", "Failed / Retry", "Blocked"):
        assert "(none)" in segments[label]
    assert "T001" in segments["Verified"]
    assert "T002" in segments["Verified"]


def test_run_and_plan_narrow_tiny_and_empty_states_never_overflow() -> None:
    cases = [
        (payload(), None),
        (payload(run_workspace()), "missing"),
        (
            payload(workspace("empty", tickets=[], features=[])),
            "empty",
        ),
        (payload(run_workspace()), "run"),
    ]
    for data, slug in cases:
        for area in ("run", "plan"):
            for width in (1, 2, 3, 4, 10, 20, 40, 60, 100, 140):
                for height in (1, 2, 3, 4, 6, 10, 24):
                    lines = render.render_screen(
                        data,
                        project="/tmp/project",
                        selected_slug=slug,
                        width=width,
                        height=height,
                        active_area=area,
                        now=NOW,
                    )
                    assert len(lines) == height
                    for line in lines:
                        assert render.display_width(
                            "".join(span.text for span in line)
                        ) == width
    for area in ("run", "plan"):
        no_workspaces = text(
            render.view_body_lines(payload(), None, area=area, width=80)
        )
        assert "No planning workspaces in this project." in no_workspaces
        missing = text(
            render.view_body_lines(
                payload(run_workspace()), "missing", area=area, width=80
            )
        )
        assert "Select a workspace." in missing
    run_empty = text(
        render.view_body_lines(
            payload(workspace("empty", tickets=[], features=[])),
            "empty",
            area="run",
            width=80,
        )
    )
    assert "No tickets in this workspace." in run_empty
    plan_empty = text(
        render.view_body_lines(
            payload(workspace("empty", tickets=[], features=[])),
            "empty",
            area="plan",
            width=80,
        )
    )
    assert "(no tickets)" in plan_empty


def test_timeline_merges_events_newest_first_with_all_descriptions_and_details() -> None:
    alpha_events = [
        timeline_event("workspace_start", "2026-12-20T09:00:00Z"),
        timeline_event("ticket_start", "2026-12-21T10:00:00Z", ticket="T001"),
        timeline_event(
            "verification_start",
            "2026-12-21T10:05:00Z",
            ticket="T001",
            attempt=1,
        ),
        timeline_event(
            "verification_failure",
            "2026-12-21T10:10:00Z",
            ticket="T001",
            note="suite failed on lint",
        ),
        timeline_event(
            "verification_retry",
            "2026-12-21T10:15:00Z",
            ticket="T001",
            attempt=2,
        ),
        timeline_event(
            "verification_pass",
            "2026-12-21T10:20:00Z",
            ticket="T001",
            commit="abcdef1234567890",
            note="all checks green",
        ),
    ]
    beta_events = [
        timeline_event("workspace_start", "2026-12-21T10:20:00Z", ticket="B001"),
        timeline_event("ticket_start", "2026-12-22T08:00:00Z", ticket="B001"),
        timeline_event(
            "ticket_block",
            "2026-12-22T08:10:00Z",
            ticket="B001",
            note="waiting on review",
        ),
        timeline_event(
            "ticket_pending_reset",
            "2026-12-22T08:20:00Z",
            ticket="B001",
        ),
        timeline_event("awaiting_confirmation", "2026-12-22T08:30:00Z"),
        timeline_event(
            "report_confirmed",
            "2026-12-22T08:40:00Z",
            note="accepted by reviewer",
        ),
        timeline_event("report_rejected", "2026-12-22T08:50:00Z"),
        timeline_event("workspace_resume", "2026-12-22T09:00:00Z"),
        timeline_event(
            "ticket_start",
            "2026-12-22T15:30:00+02:00",
            ticket="B002",
            commit="0123456789abcdef",
        ),
    ]
    alpha = workspace(
        "alpha",
        execution={"events": alpha_events},
        updated_at="2026-12-22T10:00:00Z",
    )
    beta = workspace(
        "beta",
        title="Beta requirement",
        execution={"events": beta_events},
        updated_at="2026-12-22T11:00:00Z",
    )
    data = payload(alpha, beta)
    lines = render.timeline_lines(data, "beta", width=180, now=NOW)
    rendered = text(lines)
    assert "Timeline" in rendered

    for expected in (
        "12-22 13:30:00",
        "beta",
        "B002",
        "ticket start",
        "commit 0123456789abcdef",
        "12-22 09:00:00",
        "workspace resume",
        "12-22 08:50:00",
        "rejected report",
        "12-22 08:40:00",
        "confirmed report",
        "accepted by reviewer",
        "12-22 08:30:00",
        "awaiting confirmation",
        "12-22 08:20:00",
        "ticket pending reset",
        "12-22 08:10:00",
        "ticket blocked",
        "waiting on review",
        "12-22 08:00:00",
        "12-21 10:20:00",
        "verification pass",
        "abcdef1234567890",
        "all checks green",
        "12-21 10:15:00",
        "verification retry",
        "12-21 10:10:00",
        "verification failure",
        "suite failed on lint",
        "12-21 10:05:00",
        "verification start",
        "12-21 10:00:00",
        "12-20 09:00:00",
        "workspace start",
        "alpha",
        "T001",
    ):
        assert expected in rendered

    ordered = (
        "12-22 13:30:00",
        "12-22 09:00:00",
        "12-22 08:50:00",
        "12-22 08:40:00",
        "12-22 08:30:00",
        "12-22 08:20:00",
        "12-22 08:10:00",
        "12-22 08:00:00",
        "12-21 10:20:00",
        "12-21 10:15:00",
        "12-21 10:10:00",
        "12-21 10:05:00",
        "12-21 10:00:00",
        "12-20 09:00:00",
    )
    positions = [rendered.index(marker) for marker in ordered]
    assert positions == sorted(positions)

    selected_rows = [
        "".join(span.text for span in line)
        for line in lines
        if any(span.style == "selected" for span in line)
    ]
    assert selected_rows
    assert all("beta" in row for row in selected_rows)

    plain_start = next(
        row
        for row in rendered.splitlines()
        if "alpha" in row and "workspace start" in row
    )
    assert "alpha" in plain_start
    assert "T001" not in plain_start


def test_timeline_equal_timestamps_use_workspace_display_order_and_event_order() -> None:
    same_time = "2026-12-22T10:00:00Z"
    alpha = workspace(
        "alpha",
        execution={
            "events": [
                timeline_event("ticket_start", same_time, ticket="T001"),
                timeline_event("verification_start", same_time, ticket="T001"),
            ]
        },
        updated_at="2026-12-22T09:00:00Z",
    )
    beta = workspace(
        "beta",
        execution={
            "events": [
                timeline_event("workspace_start", same_time),
            ]
        },
        updated_at="2026-12-22T11:00:00Z",
    )
    data = payload(alpha, beta)
    display_order = [item["slug"] for item in metrics.sidebar_workspaces(data, NOW)]
    assert display_order == ["beta", "alpha"]
    rendered = text(render.timeline_lines(data, None, width=160, now=NOW))
    positions = [
        rendered.index(marker)
        for marker in ("workspace start", "ticket start", "verification start")
    ]
    assert positions == sorted(positions)
    assert rendered.count("12-22 10:00:00") == 3
    assert rendered == text(render.timeline_lines(data, None, width=160, now=NOW))


def test_timeline_empty_legacy_and_malformed_states() -> None:
    empty = text(render.timeline_lines(payload(), None, width=80, now=NOW))
    assert "No execution events recorded." in empty
    legacy = text(
        render.timeline_lines(payload(workspace()), "alpha", width=80, now=NOW)
    )
    assert "No execution events recorded." in legacy
    malformed_workspace = workspace("broken", execution="not-a-summary")
    bad_events_workspace = workspace(
        "bad-events",
        execution={"events": "not-a-list"},
    )
    malformed_only = text(
        render.timeline_lines(
            payload(malformed_workspace, bad_events_workspace),
            None,
            width=80,
            now=NOW,
        )
    )
    assert "No execution events recorded." in malformed_only

    mixed = workspace(
        "mixed",
        execution={
            "events": [
                "not-an-object",
                {"type": "ticket_start"},
                {"timestamp": "2026-12-22T10:00:00Z"},
                {"type": "ticket_start", "timestamp": "not-a-time"},
                {"type": "", "timestamp": "2026-12-22T10:00:00Z"},
                {"type": "unknown_event", "timestamp": "2026-12-22T10:00:00Z"},
                timeline_event(
                    "verification_pass",
                    "2026-12-22T10:05:00Z",
                    ticket="T001",
                    note="kept",
                ),
            ]
        },
    )
    rendered = text(
        render.timeline_lines(payload(mixed), "mixed", width=120, now=NOW)
    )
    assert "12-22 10:05:00" in rendered
    assert "verification pass" in rendered
    assert "kept" in rendered
    assert "unknown_event" not in rendered
    assert rendered.count("verification pass") == 1


def test_timeline_narrow_truncates_sanitizes_and_never_overflows() -> None:
    long_note = "review " + "x" * 160 + "\x1b[31mred\x07\nnext\tline"
    long_commit = "abcdef0123456789" * 6
    event = workspace(
        "alpha",
        execution={
            "events": [
                timeline_event(
                    "verification_pass",
                    "2026-12-22T10:05:00Z",
                    ticket="T001",
                    commit=long_commit,
                    note=long_note,
                )
            ]
        },
    )
    data = payload(event)
    for width in (20, 30, 48, 70, 100):
        lines = render.timeline_lines(
            data, "alpha", width=width, include_title=False, now=NOW
        )
        rendered = text(lines)
        assert all(render.display_width(line) <= width for line in rendered.splitlines())
        assert len(rendered.splitlines()) == len(lines)
        assert "\x1b" not in rendered
        assert "\x07" not in rendered
        assert "\t" not in rendered
        if width >= 30:
            assert "…" in rendered
        if width >= 48:
            assert "alpha" in rendered
            assert "verification pass" in rendered
        if width >= 70:
            assert "commit" in rendered

    for width in (1, 2, 3, 4, 10, 20, 40, 70):
        for height in (1, 2, 3, 4, 6, 10, 24):
            lines = render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=width,
                height=height,
                active_area="timeline",
                loaded_at=NOW,
                now=NOW,
            )
            assert len(lines) == height
            assert all(
                render.display_width("".join(span.text for span in line)) == width
                for line in lines
            )


def test_timeline_body_includes_events_without_stage_rail_leftovers() -> None:
    event_workspace = workspace(
        "alpha",
        execution={
            "events": [
                timeline_event(
                    "workspace_start",
                    "2026-12-22T10:00:00Z",
                )
            ]
        },
    )
    body = text(
        render.view_body_lines(
            payload(event_workspace), "alpha", area="timeline", width=100, now=NOW
        )
    )
    assert "workspace start" in body
    assert "Stage progress" not in body
    assert "approved/verified" not in body


def test_area_tabs_and_footer_highlight_active_area() -> None:
    active = render.area_tabs_line("run", 60)
    rendered = render.plain_text([active])
    assert "▌ 2 Run" in rendered
    assert "1 Portfolio" in rendered
    assert "3 Plan" in rendered
    assert "4 Timeline" in rendered
    assert any(span.style == "area_board" for span in active)
    flow_tabs = render.plain_text([render.area_tabs_line("flow", 60)])
    assert "▌ Flow" in flow_tabs
    assert "▌ 1 Portfolio" not in flow_tabs
    styles = {
        area: next(
            span.style
            for span in render.area_tabs_line(area, 80)
            if render.AREA_TITLES[area] in span.text and "▌" not in span.text
        )
        for area in ("portfolio", "run", "plan", "timeline", "flow")
    }
    assert styles == {
        "portfolio": "area_workspaces",
        "run": "area_board",
        "plan": "area_workspaces",
        "timeline": "area_timeline",
        "flow": "area_flow",
    }

    assert "j/k workspace" in render.plain_text([render.footer_line("portfolio")])
    assert "Enter plan" not in render.plain_text([render.footer_line("portfolio")])
    assert "h/l lane" in render.plain_text([render.footer_line("run")])
    assert "Enter plan" in render.plain_text([render.footer_line("run")])
    assert "Enter plan" in render.plain_text([render.footer_line("timeline")])
    assert "g back" in render.plain_text([render.footer_line("flow")])
    assert "1-5 view" in render.plain_text([render.footer_line("portfolio")])


def test_header_sidebar_and_active_view_layout() -> None:
    data = payload(
        workspace(
            "alpha",
            attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"},
            updated_at="2026-12-17T10:00:00Z",
        ),
        workspace("beta", title="Beta requirement", updated_at="2026-12-18T09:30:00Z"),
    )
    width, height = 140, 60
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=width,
        height=height,
        active_area="plan",
    )
    screen_text = text(lines)
    assert "◆ sek" in screen_text
    assert "/tmp/project" in screen_text
    assert "● live" in screen_text
    assert "SPEC STATUS" not in screen_text
    for expected in (
        "Progress",
        "Developing",
        "Verifying",
        "Blocked",
        "Features",
        "Tickets",
    ):
        assert expected in screen_text
    assert "WORKSPACES" in screen_text
    assert "2 workspaces" in screen_text
    assert "AWAITING APPROVAL" in screen_text
    assert "IN PROGRESS" in screen_text
    assert "▌ 3 Plan" in screen_text
    assert "  2 Run" in screen_text
    assert "◆ Alpha requirement" in screen_text
    assert "REQ-001" in screen_text
    assert "First done ticket" in screen_text
    assert "Pending  1" not in screen_text
    assert "Level 0" not in screen_text

    inner_w, _ = render.frame_inner_size(width, height)
    left_w, right_w = render.column_widths(inner_w)
    assert left_w == 34
    assert right_w > 60
    body = [line[2:-2] for line in screen_text.splitlines()[2:-2]]
    assert sum(1 for line in body if line.count("│") == 1) >= 20

    # Scrolling moves the active view body while the header and sidebar stay fixed.
    short_top = text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="alpha",
            width=width,
            height=24,
            active_area="plan",
            scroll=0,
        )
    )
    scrolled = text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="alpha",
            width=width,
            height=24,
            active_area="plan",
            scroll=6,
        )
    )
    assert "/tmp/project" in scrolled
    assert "2 workspaces" in scrolled
    assert "▌ 3 Plan" in scrolled
    assert scrolled != short_top


def test_active_view_shows_only_selected_area() -> None:
    data = payload(workspace())
    area_markers = {
        "portfolio": ("Portfolio · 1 workspaces",),
        "run": ("In Progress", "Verifying", "Ready", "Failed / Retry", "Blocked", "Verified"),
        "plan": ("Stages", "Alpha feature"),
        "timeline": ("No execution events recorded.",),
        "flow": ("Level 0",),
    }
    forbidden = {
        "portfolio": ("In Progress", "Level 0", "Alpha feature"),
        "run": ("Stages", "Level 0"),
        "plan": ("In Progress", "Level 0"),
        "timeline": ("Stages", "In Progress"),
        "flow": ("Stages", "In Progress"),
    }
    tab_markers = {
        "portfolio": "▌ 1 Portfolio",
        "run": "▌ 2 Run",
        "plan": "▌ 3 Plan",
        "timeline": "▌ 4 Timeline",
        "flow": "▌ Flow",
    }
    for area, markers in area_markers.items():
        screen_text = text(
            render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=140,
                height=40,
                active_area=area,
            )
        )
        assert tab_markers[area] in screen_text
        for marker in markers:
            assert marker in screen_text
        for marker in forbidden[area]:
            assert marker not in screen_text


def test_views_render_without_duplicate_workspace_headers() -> None:
    data = payload(workspace())
    for area in ("portfolio", "run", "plan", "timeline", "flow"):
        body = text(render.view_body_lines(data, "alpha", area=area, width=100))
        assert "◆ Alpha requirement" not in body
        if area == "portfolio":
            assert "Portfolio" in body and "Alpha requirement" in body
        if area == "run":
            assert "In Progress" in body and "Ready" in body and "Verified" in body
        if area == "plan":
            assert "Stages" in body and "Features" in body
        if area == "timeline":
            assert "No execution events recorded." in body
            assert "Stage progress" not in body
        if area == "flow":
            assert "Level 0" in body and "Ticket flow" not in body
    tabs = text([render.area_tabs_line("portfolio", 100)])
    for title in ("Portfolio", "Run", "Plan", "Timeline"):
        assert tabs.count(title) == 1


def test_active_tab_marker_moves_between_views() -> None:
    data = payload(workspace())
    tab_markers = {
        "portfolio": "▌ 1 Portfolio",
        "run": "▌ 2 Run",
        "plan": "▌ 3 Plan",
        "timeline": "▌ 4 Timeline",
        "flow": "▌ Flow",
    }
    for area in tab_markers:
        screen_text = text(
            render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=140,
                height=40,
                active_area=area,
            )
        )
        assert tab_markers[area] in screen_text
        for other, marker in tab_markers.items():
            if other != area:
                assert marker not in screen_text


def test_views_follow_selected_workspace() -> None:
    alpha = workspace(
        "alpha",
        title="Alpha requirement",
        execution={
            "events": [
                timeline_event("workspace_start", "2026-12-21T09:00:00Z"),
            ]
        },
    )
    beta = workspace(
        "beta",
        title="Beta requirement",
        execution={
            "events": [
                timeline_event("workspace_start", "2026-12-21T10:00:00Z"),
            ]
        },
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
    alpha_detail = text(render.view_body_lines(data, "alpha", area="plan", width=80))
    beta_detail = text(render.view_body_lines(data, "beta", area="plan", width=80))
    assert "Alpha feature" in alpha_detail
    assert "Beta feature" not in alpha_detail
    assert "Beta feature" in beta_detail
    assert "Alpha feature" not in beta_detail

    alpha_run = text(render.view_body_lines(data, "alpha", area="run", width=80))
    beta_run = text(render.view_body_lines(data, "beta", area="run", width=80))
    assert "T001" in alpha_run and "T009" not in alpha_run
    assert "T009" in beta_run and "T001" not in beta_run

    alpha_flow = text(render.view_body_lines(data, "alpha", area="flow", width=80))
    beta_flow = text(render.view_body_lines(data, "beta", area="flow", width=80))
    assert "T001" in alpha_flow and "T009" not in alpha_flow
    assert "T009" in beta_flow and "T001" not in beta_flow

    alpha_context = text(
        [render.workspace_context_line(render._workspace(data, "alpha"), 80)]
    )
    beta_context = text(
        [render.workspace_context_line(render._workspace(data, "beta"), 80)]
    )
    assert "Alpha requirement" in alpha_context
    assert "Beta requirement" in beta_context
    alpha_timeline = text(
        render.view_body_lines(
            data, "alpha", area="timeline", width=80, now=NOW
        )
    )
    beta_timeline = text(
        render.view_body_lines(data, "beta", area="timeline", width=80, now=NOW)
    )
    assert "alpha" in alpha_timeline and "beta" in alpha_timeline
    assert alpha_timeline == beta_timeline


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
    assert "/tmp/project" in screen_text
    assert "WORKSPACES" in screen_text
    assert "1 workspaces" in screen_text
    assert "▌ 1 Portfolio" in screen_text
    assert "Alpha requirement" in screen_text
    assert "3/5" in screen_text
    assert len(screen_text.splitlines()) == height


def test_sidebar_keeps_selection_visible_and_orders_by_time_inside_group() -> None:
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
    lines = render.sidebar_lines(data, "ws00", width=40, height=16)
    assert len(lines) <= 16
    rendered = text(lines)
    assert "14 workspaces" in rendered
    assert "ws00" in rendered
    assert "more" in rendered
    assert rendered.index("ws-newest") < rendered.index("ws00")
    full = render.plain_text(render.sidebar_lines(data, "ws00", width=40))
    assert full.index("ws-newest") < full.index("ws00")
    assert full.index("ws00") < full.index("ws-missing")
    selected = [
        line
        for line in render.sidebar_lines(data, "ws00", width=40)
        if any(span.style == "selected" for span in line)
    ]
    assert len(selected) == 2
    assert "ws00" in render.plain_text(selected)


def test_render_screen_shows_single_active_view_and_footer() -> None:
    data = payload(
        workspace(
            attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"}
        )
    )
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="alpha",
        width=120,
        height=50,
        active_area="run",
    )
    screen_text = text(lines)
    assert "1 Overview" not in screen_text
    assert "2 Workspaces" not in screen_text
    assert "5 Flow" not in screen_text
    assert "/tmp/project" in screen_text
    assert "h/l lane" in screen_text
    assert "▌ 2 Run" in screen_text
    assert "In Progress" in screen_text
    assert "First done ticket" in screen_text
    assert "Alpha feature" not in screen_text
    assert "Stages" not in screen_text
    assert "Level 0" not in screen_text
    assert "Ticket flow" not in screen_text


def test_area_switch_resets_scroll_and_named_commands(tmp_path: Path) -> None:
    data = payload(workspace())
    session = Session(tmp_path / "project", lambda project: data)
    width, height = 120, 20
    session.set_area("flow")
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
    assert "Level 0" in screen_text
    assert "Ticket flow" not in screen_text
    assert "g back" in screen_text

    session.scroll = 5
    assert session.run_command("dashboard") is True
    assert session.active_area == "dashboard"
    assert session.scroll == 0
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
    assert "↑↓ workspace" in top_text
    assert "Tab focus" in top_text
    assert "Requirement" in top_text

    assert session.run_command("workspaces") is True
    assert session.active_area == "plan"
    assert session.scroll == 0
    workspaces = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug=session.selected_slug,
        scroll=session.scroll,
        width=width,
        height=height,
        active_area=session.active_area,
    )
    workspaces_text = text(workspaces)
    assert "▌ 3 Plan" in workspaces_text
    assert "g flow" in workspaces_text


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
    assert state.action_for_key("1") == "area-portfolio"
    assert state.action_for_key("2") == "area-run"
    assert state.action_for_key("3") == "area-plan"
    assert state.action_for_key("4") == "area-timeline"
    assert state.action_for_key("5") == "area-agents"
    assert state.action_for_key("tab") == "next-area"
    assert state.action_for_key("shift-tab") == "prev-area"
    assert state.AREAS == ("portfolio", "run", "plan", "timeline", "agents")
    assert app._map_key(ord("2")) == "area-run"
    assert app._map_key(ord("4")) == "area-timeline"
    assert app._map_key(ord("5")) == "area-agents"
    assert app._map_key(9) == "next-area"
    assert app._map_key(353) == "prev-area"
    assert app._map_key(ord("g")) == "toggle-flow"


def test_session_cycles_areas_and_resets_scroll(tmp_path: Path) -> None:
    data = payload(workspace())
    session = Session(tmp_path / "project", lambda project: data)
    assert session.active_area == "dashboard"
    session.scroll_by(1, 5)
    assert session.scroll == 5
    session.cycle_area(1)
    assert session.active_area == "portfolio"
    assert session.scroll == 0
    session.scroll = 3
    session.cycle_area(3)
    assert session.active_area == "timeline"
    assert session.scroll == 0
    session.cycle_area(-1)
    assert session.active_area == "plan"
    session.set_area("unknown")
    assert session.active_area == "plan"
    session.set_area("run")
    assert session.active_area == "run"
    session.cycle_area(1)
    assert session.active_area == "plan"
    session.cycle_area(1)
    assert session.active_area == "timeline"
    session.cycle_area(1)
    assert session.active_area == "agents"
    session.cycle_area(1)
    assert session.active_area == "portfolio"



def test_session_run_lane_card_navigation_clamps_and_resets(tmp_path: Path) -> None:
    run = run_workspace()
    run["updated_at"] = "2026-12-20T10:00:00Z"
    beta = workspace(
        "beta",
        title="Beta requirement",
        features=[],
        tickets=[ticket("B001", status="pending", title="Beta ticket")],
        updated_at="2026-12-19T10:00:00Z",
    )
    holder = {"data": payload(run, beta)}
    session = Session(tmp_path / "project", lambda project: holder["data"])
    assert session.selected_slug == "run"
    session.set_area("run")
    assert session.board_selection() == (0, 0)
    session.move_vertical(1)
    assert session.board_selection() == (0, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (1, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (2, 0)
    session.move_vertical(1)
    assert session.board_selection() == (2, 1)
    session.move_vertical(1)
    assert session.board_selection() == (2, 2)
    session.move_vertical(1)
    assert session.board_selection() == (2, 2)
    session.move_vertical(-10)
    assert session.board_selection() == (2, 0)
    session.move_vertical(1)
    session.move_horizontal(-1)
    assert session.board_selection() == (1, 0)
    session.move_horizontal(-1)
    assert session.board_selection() == (0, 0)
    session.move_horizontal(-1)
    assert session.board_selection() == (0, 0)
    session.move_horizontal(10)
    assert session.board_selection() == (5, 0)
    session.move_horizontal(1)
    assert session.board_selection() == (5, 0)
    session.move_horizontal(-10)
    assert session.board_selection() == (0, 0)
    session.move_horizontal(3)
    session.move_vertical(1)
    assert session.board_selection() == (3, 1)
    assert session.selected_slug == "run"

    updated = run_workspace()
    updated["updated_at"] = run["updated_at"]
    updated["execution"]["failed"] = []
    for item in updated["tickets"]:
        if item["id"] == "T007":
            item["implementation"] = "verified"
    holder["data"] = payload(updated, beta)
    assert session.refresh(now=NOW) is True
    assert session.selected_slug == "run"
    assert session.active_area == "run"
    assert session.board_selection() == (3, 0)

    session.set_area("plan")
    session.move_vertical(1)
    assert session.selected_slug == "beta"
    assert session.board_selection() == (0, 0)
    session.move_vertical(-1)
    assert session.selected_slug == "run"
    session.set_area("run")
    session.move_horizontal(2)
    session.move_vertical(1)
    assert session.board_selection() == (2, 1)
    session.open_selection()
    assert session.active_area == "plan"
    assert session.board_selection() == (2, 1)
    session.open_selection()
    assert session.active_area == "plan"


def test_plan_retains_detail_and_context_bar_while_run_is_execution_focused() -> None:
    ws = workspace(
        "alpha",
        attention={"kind": "approval", "stage": "tickets", "message": "Plan ready"},
        implementation={
            "status": "in-progress",
            "verified": 1,
            "total": 3,
            "problems": [],
            "awaiting_confirmation": False,
        },
        execution={
            "started_at": "2026-12-17T10:00:00Z",
            "developing": [
                execution_entry(
                    "T002",
                    "in-progress",
                    started_at="2026-12-17T11:30:00Z",
                )
            ],
            "verifying": [],
            "retrying": [],
            "ready": ["T003"],
            "next": "T003",
            "failed": [],
            "blocked": [],
            "awaiting_confirmation": False,
            "recent_events": [],
            "events": [],
        },
        published={"repo": "ZhangPeibin/sek", "issues": [], "problems": []},
        tickets=[
            {
                **ticket(
                    "T001",
                    status="done",
                    title="First done ticket",
                    checked=2,
                    total=2,
                    issue=12,
                ),
                "implementation": "verified",
                "implementation_commit": "abc12345",
                "implementation_attempts": 1,
            },
            {
                **ticket(
                    "T002",
                    status="in-progress",
                    title="Work in progress ticket",
                    blocked_by=["T001"],
                    checked=1,
                    total=4,
                ),
                "implementation": "in-progress",
                "implementation_commit": "def67890",
                "implementation_attempts": 2,
                "implementation_note": "working on the login flow",
            },
            {
                **ticket(
                    "T003",
                    status="pending",
                    title="Waiting ticket",
                    checked=0,
                    total=3,
                ),
                "implementation": "pending",
            },
        ],
    )
    data = payload(ws)
    context = text([render.workspace_context_line(ws, 120)])
    for expected in (
        "Alpha requirement",
        "REQ-001",
        "in-progress",
        "60%",
        "✓",
    ):
        assert expected in context

    for area in ("run", "plan"):
        screen_text = text(
            render.render_screen(
                data,
                project="/tmp/project",
                selected_slug="alpha",
                width=140,
                height=60,
                active_area=area,
                now=NOW,
            )
        )
        assert "◆ Alpha requirement" in screen_text
        assert "REQ-001" in screen_text
        assert "60%" in screen_text

    plan = text(
        render.render_screen(
            data,
            project="/tmp/project",
            selected_slug="alpha",
            width=140,
            height=80,
            active_area="plan",
            now=NOW,
        )
    )
    for expected in (
        "Stages",
        "requirement",
        "code-plan",
        "specs",
        "tickets",
        "final-check",
        "Implementation",
        "1/3 verified",
        "Attention",
        "approval",
        "Plan ready",
        "Features",
        "F001",
        "Alpha feature",
        "[spec ready]",
        "Spec ✓",
        "Tickets",
        "Implement",
        "Confirm",
        "First done ticket",
        "Work in progress ticket",
        "2/2",
        "1/4",
        "blocked by T001",
        "impl: verified",
        "impl: in-progress",
        "impl note: working on the login flow",
        "commit abc12345",
        "https://github.com/ZhangPeibin/sek/issues/12",
    ):
        assert expected in plan

    run_body = text(
        render.view_body_lines(data, "alpha", area="run", width=120, now=NOW)
    )
    for expected in ("In Progress", "Ready", "Verified", "T002", "start 11:30"):
        assert expected in run_body
    for absent in ("Stages", "Features", "impl note", "issues/12"):
        assert absent not in run_body
