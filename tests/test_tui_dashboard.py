from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sek.tui import metrics, render
from sek.tui.state import Session

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def stage(stage_id: str, status: str) -> dict:
    return {"id": stage_id, "status": status}


def ticket(
    ticket_id: str,
    title: str,
    *,
    phase: str | None = None,
    status: str = "pending",
    blocked_by: list[str] | None = None,
    scope: str = "",
    attempts: int = 0,
) -> dict:
    data = {
        "id": ticket_id,
        "title": title,
        "scope": scope,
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


def workspace(slug: str = "payment-retries", **overrides) -> dict:
    data = {
        "slug": slug,
        "title": "Payment retries",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "stages": [
            stage("requirement", "approved"),
            stage("code-plan", "verified"),
            stage("specs", "verified"),
            stage("tickets", "approved"),
            stage("final-check", "pending"),
        ],
        "features": [
            {
                "id": "F001",
                "title": "Retries",
                "spec_ready": True,
                "tickets": ["T-021", "T-022", "T-023", "T-020"],
            }
        ],
        "tickets": [
            ticket(
                "T-020",
                "Define retry settings",
                phase="verified",
                status="done",
                scope="Choose retry limits and backoff defaults.",
            ),
            ticket(
                "T-021",
                "Implement retry policy",
                phase="in-progress",
                status="in-progress",
                blocked_by=["T-020"],
                scope="Add retry limits and backoff to payment requests.",
                attempts=1,
            ),
            ticket("T-022", "Add retry integration tests", phase="pending"),
            ticket("T-023", "Verify timeout behavior", phase="verifying"),
        ],
        "implementation": {
            "status": "in-progress",
            "verified": 6,
            "total": 9,
            "problems": [],
            "awaiting_confirmation": False,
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
            "features": 1,
            "tickets": sum(len(item.get("tickets") or []) for item in workspaces),
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def text(lines: list[list[render.Span]]) -> str:
    return render.plain_text(lines)


def test_dashboard_lines_render_workspace_progress_stages_tickets_and_detail() -> None:
    lines = render.dashboard_lines(
        payload(workspace()),
        "payment-retries",
        selected_ticket="T-021",
        width=100,
        now=NOW,
    )
    rendered = text(lines)
    rows = rendered.splitlines()
    assert rows[0].startswith("◆ payment-retries")
    assert rows[0].endswith("● in-progress")
    assert "Progress" in rendered and "67%" in rendered
    assert "████" in rendered
    assert "╭─ ✓ Requirement " in rendered
    assert "╭─ ✓ Code Plan " in rendered
    assert "╭─ ✓ Specs " in rendered
    assert "╭─ ✓ Tickets " in rendered
    assert "╭─ ○ Final Check " in rendered
    assert "╭─ ◐ Implement " in rendered
    assert "╭─ ◐ Verify " in rendered
    assert "╭" in rendered and "╰" in rendered
    assert "─▶" in rendered
    assert rendered.count("▼") == 6
    assert "✓ done  ◐ active  ○ pending  ! failed" in rendered
    assert "Collect" in rendered
    assert "F001" in rendered and "Retries" in rendered
    assert "T-021" in rendered and "Implement" in rendered
    assert "TICKETS" in rendered and "6 / 9 verified" in rendered
    assert "ID" in rendered and "Title" in rendered and "Status" in rendered
    assert "Developing" in rendered
    assert "Pending" in rendered
    assert "Verifying" in rendered
    assert "Verified" in rendered
    assert "T-021  ·  Implement retry policy" in rendered
    assert "Phase" in rendered and "Development" in rendered
    assert "Depends on" in rendered and "T-020  ✓ verified" in rendered
    assert "Scope" in rendered
    assert "Add retry limits and backoff to payment requests." in rendered
    assert any(set(row.strip()) == {"─"} for row in rows)


def test_dashboard_selected_workspace_and_ticket_use_selection_styles() -> None:
    data = payload(workspace(), workspace("other", tickets=[]))
    lines = render.render_screen(
        data,
        project="/tmp/project",
        selected_slug="payment-retries",
        selected_ticket="T-021",
        active_area="dashboard",
        width=140,
        height=200,
        loaded_at=NOW,
        now=NOW,
    )
    spans = [span for line in lines for span in line]
    assert any(span.style == "monitor_focus" and "Payment retries" in span.text for span in spans)
    assert not any(span.style == "monitor_focus" and "T-021" in span.text for span in spans)
    rendered = text(lines)
    assert "1 Portfolio" not in rendered and "2 Run" not in rendered
    for hint in ("↑↓ 选择", "Tab 切换", "Enter 进入", "? 帮助", "q 退出"):
        assert hint in rendered
    assert "记录更新 2026-12-22 11:00 UTC" in rendered
    assert "工作区" in rendered and "payment-retries" in rendered
    assert "Implement retry policy" in rendered


def test_dashboard_ticket_detail_fallbacks_and_empty_tickets() -> None:
    ws = workspace(
        tickets=[
            ticket("T001", "No scope ticket", phase="pending"),
            ticket("T002", "Missing blocker", phase="pending", blocked_by=["T999"]),
        ],
        implementation=None,
    )
    rendered = text(
        render.dashboard_lines(
            payload(ws), ws["slug"], selected_ticket="T001", width=90, now=NOW
        )
    )
    assert "T001  ·  No scope ticket" in rendered
    assert "Depends on" in rendered
    assert "—" in rendered
    assert "Scope" in rendered
    assert "0 / 2 done" in rendered
    rendered_missing = text(
        render.dashboard_lines(
            payload(ws), ws["slug"], selected_ticket="T002", width=90, now=NOW
        )
    )
    assert "T999  missing" in rendered_missing

    empty = workspace("empty", tickets=[], implementation=None)
    empty_rendered = text(
        render.dashboard_lines(payload(empty), "empty", width=90, now=NOW)
    )
    assert "0 / 0 done" in empty_rendered
    assert "(no tickets)" in empty_rendered
    assert "Phase" not in empty_rendered


def test_dashboard_scope_wraps_and_narrow_widths_stay_bounded() -> None:
    long_scope = " ".join(["retry policy"] * 30)
    ws = workspace(tickets=[ticket("T001", "Long scope", phase="in-progress", scope=long_scope)])
    lines = render.dashboard_lines(payload(ws), ws["slug"], width=60, now=NOW)
    for line in lines:
        assert render.display_width(render.plain_text([line])) <= 60
    rendered = text(lines)
    assert "Scope" in rendered
    assert "retry policy" in rendered

    for width in range(1, 50):
        for line in render.dashboard_lines(payload(ws), ws["slug"], width=width, now=NOW):
            assert render.display_width(render.plain_text([line])) <= width


def test_dashboard_stage_rail_reflects_implementation_and_approval() -> None:
    awaiting = workspace(
        "awaiting",
        status="done",
        tickets=[
            ticket("T020", "First verified", phase="verified", status="done"),
            ticket("T021", "Second verified", phase="verified", status="done"),
        ],
        implementation={
            "status": "in-progress",
            "verified": 2,
            "total": 2,
            "problems": [],
            "awaiting_confirmation": True,
        },
    )
    rendered = text(
        render.dashboard_lines(payload(awaiting), "awaiting", width=90, now=NOW)
    )
    assert "╭─ ✓ Requirement " in rendered
    assert "╭─ ✓ Implement " in rendered
    assert "╭─ ◐ Verify " in rendered
    assert "2 / 2 verified" in rendered

    failed = workspace(
        "failed",
        implementation={
            "status": "failed",
            "verified": 0,
            "total": 2,
            "problems": [],
            "awaiting_confirmation": False,
        },
    )
    failed_text = text(
        render.dashboard_lines(payload(failed), "failed", width=90, now=NOW)
    )
    assert "╭─ ! Implement " in failed_text
    assert "╭─ ! Verify " in failed_text


def test_session_dashboard_focus_ticket_selection_and_refresh_clamping(
    tmp_path: Path,
) -> None:
    alpha = workspace(
        "alpha",
        tickets=[
            ticket("T001", "Alpha one", phase="pending"),
            ticket("T002", "Alpha two", phase="pending"),
        ],
        updated_at="2026-12-22T11:00:00Z",
    )
    beta = workspace(
        "beta",
        tickets=[ticket("T003", "Beta one", phase="pending")],
        updated_at="2026-12-22T10:00:00Z",
    )
    holder = {"data": payload(alpha, beta)}
    session = Session(tmp_path / "project", lambda project: holder["data"])
    assert session.active_area == "dashboard"
    assert session.focus == "workspace"
    assert session.selected_slug == "alpha"
    assert session.selected_ticket_id == "T001"

    session.move_vertical(1)
    assert session.selected_ticket_id == "T003"
    session.move_vertical(-1)
    assert session.selected_ticket_id == "T001"

    session.toggle_focus()
    assert session.focus == "tickets"
    session.move_vertical(1)
    assert session.selected_ticket_id == "T002"
    session.move_vertical(1)
    assert session.selected_ticket_id == "T002"
    session.move_vertical(-5)
    assert session.selected_ticket_id == "T001"
    session.toggle_focus()
    assert session.focus == "workspace"

    session.move_vertical(1)
    assert session.selected_slug == "beta"
    assert session.selected_ticket_id == "T003"

    holder["data"] = payload(
        alpha,
        workspace(
            "beta",
            tickets=[ticket("T004", "Beta two", phase="pending")],
            updated_at="2026-12-22T10:00:00Z",
        ),
    )
    assert session.refresh(now=NOW) is True
    assert session.selected_slug == "beta"
    assert session.selected_ticket_id == "T004"

    session.set_area("run")
    assert session.focus == "workspace"
    session.toggle_focus()
    assert session.focus == "workspace"
    session.set_area("dashboard")
    assert session.active_area == "dashboard"
    assert session.run_command("dashboard") is True
    assert session.active_area == "dashboard"


def test_dashboard_footer_highlights_active_focus() -> None:
    workspace_focus = render.footer_line("dashboard", focus="workspace")
    ticket_focus = render.footer_line("dashboard", focus="tickets")
    assert any(
        span.text == "↑↓ workspace" and span.style == "accent"
        for span in workspace_focus
    )
    assert any(
        span.text == "j/k ticket" and span.style == "muted"
        for span in workspace_focus
    )
    assert any(
        span.text == "j/k ticket" and span.style == "accent"
        for span in ticket_focus
    )
    assert any(
        span.text == "↑↓ workspace" and span.style == "muted"
        for span in ticket_focus
    )


def test_dashboard_ticket_status_labels_and_percent_helpers() -> None:
    ws = workspace()
    by_id = {item["id"]: item for item in ws["tickets"]}
    assert metrics.ticket_status_label(by_id["T-021"], ws) == "Developing"
    assert metrics.ticket_status_label(by_id["T-023"], ws) == "Verifying"
    assert metrics.ticket_status_label(by_id["T-020"], ws) == "Verified"
    assert metrics.ticket_status_label(by_id["T-022"], ws) == "Pending"
    assert metrics.ticket_phase_title(by_id["T-021"], ws) == "Development"
    assert metrics.display_percent(ws) == 67

    planning = workspace("planning", implementation=None)
    assert metrics.display_percent(planning) == 80
    assert metrics.ticket_status_label(planning["tickets"][0], planning) == "Done"


def test_dashboard_flow_boxes_start_in_one_column() -> None:
    lines = render.dashboard_lines(
        payload(workspace()), "payment-retries", width=120, now=NOW
    )
    columns = set()
    for line in lines:
        rendered = render.plain_text([line])
        if "╭" not in rendered or "╭─ " in rendered:
            continue
        columns.add(render.display_width(rendered.split("╭", 1)[0]))
    assert columns == {2, 9}


def overview(data: dict, **options) -> str:
    return text(render.render_screen(
        data, project="/tmp/project", active_area="dashboard", now=NOW,
        loaded_at=NOW, **options,
    ))


def test_bare_cli_distinguishes_verification_from_delivery(cli, monkeypatch) -> None:
    failed = workspace(status="done", implementation={
        "verified": 8, "total": 8, "status": "failed", "integration": "failed",
        "confirmation": "unconfirmed",
    })
    screens = []

    def launch(project: Path) -> int:
        session = Session(project, lambda _: payload(failed))
        screens.append(text(render.render_screen(
            session.data, project=project, active_area=session.active_area,
            selected_slug=session.selected_slug, now=NOW,
        )))
        return 0

    monkeypatch.setattr("sek.tui.interactive", lambda: True)
    monkeypatch.setattr("sek.tui.launch", launch)
    assert cli.run() == 0
    screen, = screens
    assert "工单验证 8/8" in screen and "工作区完成 0/1" in screen
    rows = screen.splitlines()
    index = next(i for i, line in enumerate(rows) if "Payment retries" in line)
    assert "8/8" in rows[index]
    assert "集成失败" in rows[index + 1] and "11:00" in rows[index + 1]
    assert "记录更新 2026-12-22 11:00" in screen


def test_dashboard_distinguishes_missing_fields_empty_and_error() -> None:
    screen = overview(payload(workspace(updated_at=None)))
    assert "项目目标 未记录" in screen and "当前版本 未记录" in screen
    assert "记录更新 未记录" in screen
    assert "工作区" in screen and "▸ Payment retries" in screen
    empty = overview(payload())
    assert "暂无规划记录" in empty and "0/0" not in empty
    error = overview(payload(), error="token=example-private")
    assert "读取错误" in error and "example-private" not in error
    assert "暂无规划记录" not in error and "工作区完成" not in error


def test_overview_uses_recorded_project_fields_and_latest_workspace() -> None:
    data = payload(
        workspace("current", status="done", implementation={
            "status": "completed", "verified": 2, "total": 2,
            "integration": "passed", "confirmation": "confirmed",
        }),
        workspace("older", updated_at="2026-12-21T12:00:00Z"),
    )
    data.update(project_goal="Safe checkout", project_version="v2")
    screen = overview(data)
    assert "项目目标 Safe checkout" in screen and "当前版本 v2" in screen
    assert "记录更新 2026-12-22 11:00 UTC" in screen
    assert "工单验证 8/11" in screen and "工作区完成 1/2" in screen


def test_load_error_does_not_log_credentials(tmp_path, caplog) -> None:
    def fail(project: Path) -> dict:
        raise OSError("token=example-private")

    session = Session(tmp_path, fail)
    assert "读取错误" in overview(session.data, error=session.error)
    assert "example-private" not in caplog.text


def test_dashboard_scrolling_and_home_keep_blocker_in_view(tmp_path) -> None:
    risk = workspace("checkout", attention={"kind": "verification", "message": "Spec failed"},
                     execution={"next": "T001"}, goal="Secure payments")
    others = [
        workspace(f"work{i}", goal=f"Goal {i}", title=f"Work {i}",
                  implementation={"integration": "passed", "verified": 1, "total": 1},
                  problems=[f"Problem {i}"],
                  stages=[{"id": "requirement", "artifacts": ["requirement-brief.md"]}])
        for i in range(9)
    ]
    session = Session(tmp_path, lambda _: payload(risk, *others))

    def screen() -> str:
        return overview(session.visible_data(), selected_slug=session.selected_slug,
                        width=90, height=18)

    for i in [*range(9), 7]:
        session.move_vertical(-1 if session.selected_slug == "work8" else 1)
        view = screen()
        assert "当前阻塞 checkout" in view and "Spec failed" in view
        assert "下一步 T001" in view and "Home" in view
        row = next(line for line in view.splitlines() if "▌ ●" in line)
        assert f"work{i}" in row and "1/1" in row and "11:00" in row
        assert f"目标 Goal {i}" in view and "结果 集成通过" in view
        assert f"问题 Problem {i}" in view
        assert f".sek/planning/work{i}/requirement-brief.md" in view

    session.focus_blocker()
    assert session.selected_slug == "checkout"
    assert "目标 Secure payments" in screen() and "结果 未记录" in screen()


def test_dashboard_missing_next_and_sensitive_reason() -> None:
    data = payload(workspace(attention={"kind": "invalid", "message": "token=example-private"}))
    view = overview(data)
    assert "下一步 未记录" in view and "example-private" not in view
    small = overview(data, height=6, width=65)
    assert "当前阻塞" in small and "▌ ● payment-retries" in small


def test_dashboard_home_reveals_blocker_outside_filter(tmp_path) -> None:
    risk = workspace("risk", implementation={
        "integration": "failed", "status": "failed", "verified": 8, "total": 8,
    })
    session = Session(tmp_path, lambda _: payload(workspace("other"), risk))
    session.start_filter()
    session.input_text = "other"
    session.submit_input()
    view = overview(session.visible_data(), selected_slug=session.selected_slug)
    assert "当前阻塞 risk" in view and "集成失败" in view
    session.focus_blocker()
    assert session.selected_slug == "risk" and session.filter == ""


def handoff_data() -> dict:
    checkout = workspace(
        "checkout", title="支付重试", goal="避免重复扣款",
        attention={"kind": "verification", "message": "回调超时"},
        stages=[{"id": "requirement", "artifacts": ["requirement-brief.md"]}],
        implementation={"status": "failed", "verified": 1, "total": 2, "integration": "failed", "confirmation": "unconfirmed"},
        tickets=[ticket("T001", "验证去重", phase="verified", status="done"),
                 ticket("T002", "修复回调超时", phase="pending")],
        execution={"next": "T002", "events": [
            {"type": "verification_pass", "timestamp": "2026-12-22T10:47:00Z",
             "ticket": "T001", "note": "token=example-private"},
        ]},
    )
    receipts = workspace(
        "receipts", title="电子收据", goal="发送收据", status="done",
        updated_at="2026-12-22T10:30:00Z",
        implementation={"status": "completed", "verified": 1, "total": 1,
                        "integration": "passed", "confirmation": "confirmed"},
        tickets=[ticket("T003", "发送收据", phase="verified", status="done")],
        execution={"events": [
            {"type": "verification_pass", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T003"},
            {"type": "report_confirmed", "timestamp": "2026-12-22T10:25:00Z"},
        ]},
    )
    return dict(payload(receipts, checkout), project_goal="保障支付安全", project_version="v2.1")


def test_handoff_scopes_activity_and_keeps_project_blocker_visible(tmp_path) -> None:
    session = Session(tmp_path, lambda _: handoff_data())
    for width, height in ((76, 32), (100, 24), (120, 30)):
        session.focus_blocker()
        for goal in ("避免重复扣款", "发送收据"):
            view = overview(session.visible_data(), selected_slug=session.selected_slug,
                            width=width, height=height)
            for expected in ("保障支付安全", "v2.1", "2026-12-22 11:00 UTC", "工单验证 2/3",
                             "工作区完成 1/2", "当前阻塞 checkout", "回调超时", "下一步 T002", goal):
                assert expected in view
            verification = next(row for row in view.splitlines() if "验证通过" in row)
            if session.selected_slug == "checkout":
                assert "10:47" in verification and "T001" in verification
                assert "报告已确认" not in view and "10:00" not in view
            else:
                confirmation = next(row for row in view.splitlines() if "报告已确认" in row)
                assert "10:00" in verification and "T003" in verification
                assert "10:25" in confirmation and "10:47" not in view
                if width >= 80:
                    assert view.index(confirmation) < view.index(verification)
            assert "example-private" not in view
            session.move_vertical(1)


def test_sensitive_attention_is_hidden_before_clipping_or_switching_views() -> None:
    for message in (
        "Cookie: session=example-private",
        "SET-cookie: sid=example-private; HttpOnly",
        "request failed\r\ncOoKiE: user=example-private",
        '{"session_id": "example-private"}',
        "session=example-private",
        "Authorization: Bearer example-private",
        "https://host/path?access_token=example-private",
    ):
        data = payload(workspace(attention={"kind": "invalid", "message": message}))
        assert overview(data).count("已隐藏") >= 2
        for area in ("dashboard", "portfolio", "plan", "run", "timeline", "board"):
            view = render.plain_text(render.render_screen(
                data, project="project", active_area=area, selected_slug="payment-retries",
                width=140, height=50,
            ))
            assert "example-private" not in view, area
    assert render.sanitize("Refresh session after cookie expiry") == "Refresh session after cookie expiry"


def test_first_screen_keeps_workflow_and_selected_ticket_visible() -> None:
    data = payload(*(workspace(f"work{i}") for i in range(10)))
    for width, height in ((64, 18), (80, 24), (100, 24), (120, 30)):
        screen = overview(data, selected_slug="work8", selected_ticket="T-023",
                          width=width, height=height)
        rows = screen.splitlines()
        assert len(rows) == height
        assert all(render.display_width(row) == width for row in rows)
        rail = next(row for row in rows if "✓ 需求" in row)
        for stage_name in ("✓ 方案", "✓ 规格", "✓ 工单", "○ 终检", "◐ 实施", "◐ 验证"):
            assert stage_name in rail
        if width < 80:
            assert "▌ ● work8" in screen and "▌ T-023  Verify timeout behavior" in screen
            assert "Verifying" in screen
        else:
            assert "┤work8├" in screen and "T-023  Verify timeout behavior" in screen
            assert "T-023  ◐ 验证中" in screen
        assert "Requirement" not in screen


def test_workflow_keeps_failed_delivery_visible_and_details_reachable() -> None:
    data = handoff_data()
    options = dict(selected_slug="checkout", width=80, height=24)
    screen = overview(data, **options)
    assert "集成失败" in screen and "! 验证" in screen
    assert "支付重试" in screen and "1/2" in next(r for r in screen.splitlines() if "支付重试" in r)
    assert "PgDn 流程" in screen
    details = overview(data, scroll=1, **options)
    assert "当前阻塞 checkout" in details
    assert "Planning in-progress" in details and "1/2 verified" in details
    assert "Session links: unlinked" in details and "Requirement" in details
