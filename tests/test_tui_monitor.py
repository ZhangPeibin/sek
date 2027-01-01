"""The monitor uses recorded work, including time spent on retries."""

from datetime import timedelta

import pytest

from sek.tui import metrics, render
from sek.tui.state import Session
from test_tui_dashboard import NOW, overview, payload, ticket, workspace


def event(key, kind, second):
    return {"ticket": key, "type": kind, "timestamp": (NOW + timedelta(seconds=second)).isoformat()}


def timed_workspace():
    return workspace(
        tickets=[ticket("T001", "安装检查", phase="verified"),
                 ticket("T002", "环境诊断", phase="verified", attempts=1),
                 ticket("T003", "修复", phase="in-progress")],
        implementation={"status": "in-progress", "verified": 2, "total": 3},
        execution={"events": [
            event("T001", "ticket_start", 0),
            event("T002", "ticket_start", 0),
            event("T001", "verification_start", 3),
            event("T001", "verification_pass", 5),
            event("T002", "verification_start", 7),
            event("T002", "verification_retry", 10),
            event("T002", "ticket_start", 30),
            event("T002", "verification_start", 44),
            event("T002", "verification_pass", 45),
            event("T003", "ticket_start", 46),
        ]},
    )


def test_parallel_events_and_retries_exclude_queue_time():
    times = metrics.ticket_timings(timed_workspace())
    assert set(times) == {"T001", "T002"}
    assert times["T001"].total == 5
    assert times["T002"].implementation == 21
    assert times["T002"].verification == 4
    assert times["T002"].finished == NOW + timedelta(seconds=45)


@pytest.mark.parametrize("change", ["missing", "invalid", "reversed", "reset", "partial"])
def test_incomplete_timings_do_not_draw_completed_samples(change):
    item = timed_workspace()
    events = item["execution"]["events"]
    if change == "missing":
        del events[4]
    elif change == "invalid":
        events[1]["timestamp"] = "broken"
    elif change == "reversed":
        events[7] = event("T002", "verification_start", 51)
    elif change == "reset":
        events.append(event("T002", "ticket_pending_reset", 50))
    else:
        del events[1:2]
    assert set(metrics.ticket_timings(item)) == {"T001"}


def test_sort_keeps_selection_and_updates_keyboard_order_after_refresh(tmp_path):
    item = timed_workspace()
    session = Session(tmp_path, lambda _: payload(item))
    assert session.selected_ticket_id == "T002"
    session.toggle_focus()
    session.move_vertical(1)
    assert session.selected_ticket_id == "T001"
    session.toggle_sort()
    assert session.selected_ticket_id == "T001"
    session.move_vertical(1)
    assert session.selected_ticket_id == "T002"
    session.open_selection()
    assert session.show_docs
    session.toggle_focus()
    assert not session.show_docs
    session.open_selection()
    assert session.focus == "tickets"
    item["tickets"].pop(1)
    session.refresh(NOW)
    assert session.selected_ticket_id == "T001"


@pytest.mark.parametrize("width,height", [(80, 24), (100, 26), (112, 32), (120, 34), (157, 46)])
def test_live_monitor_has_single_focus_and_real_durations(width, height):
    data = payload(timed_workspace())
    options = dict(width=width, height=height, selected_ticket="T002", focus="tickets")
    lines = render.render_screen(data, project="demo", active_area="dashboard", **options)
    screen = render.plain_text(lines)
    assert len(lines) == height
    assert all(render.display_width(line) == width for line in screen.splitlines())
    assert all(word in screen for word in ("工单耗时", "工作区", "项目动态", "交付进度", "耗时↓", "00:25", "00:21", "00:04"))
    assert any(0x2801 <= ord(c) <= 0x28FF for c in screen)
    assert screen.index("环境诊断") < screen.index("安装检查")
    assert "实施中" in screen
    selected = [line for line in lines if any(span.style == "monitor_focus" for span in line)]
    assert len(selected) == 1 and "T002" in render.plain_text(selected)
    ordered = overview(data, **options, sort_by_time=False)
    assert ordered.index("安装检查") < ordered.index("环境诊断")
    assert "编号↑" in ordered
    docs = overview(data, **options, show_docs=True)
    assert ".sek/planning/payment-retries/" in docs


def test_missing_events_no_fake_chart_and_secret_fields_are_redacted():
    item = timed_workspace()
    item["execution"] = {}
    item["tickets"][0].update(implemented_by="token=secret_value", implementation_commit="password=secret_value")
    view = overview(payload(item), selected_ticket="T001", width=120, height=34)
    assert "暂无完整耗时记录" in view
    assert "secret_value" not in view
    assert not any(0x2801 <= ord(c) <= 0x28FF for c in view)


def test_filter_keeps_project_history_and_times_separate_across_workspaces():
    first = timed_workspace()
    second = timed_workspace()
    second["slug"] = "other"
    second["execution"]["events"][3] = event("T001", "verification_pass", 16)
    data = dict(payload(second), all_workspaces=[first, second])
    view = overview(data, width=80, height=24, selected_ticket="T001", filter_text="other")
    assert "4 张" in view and "工单验证 4/6" in view
    assert "验证 00:13" in view and "Filter: other" in view
    assert "payment-retries" not in view


def test_compact_and_expanded_views_follow_the_same_ticket_order():
    data = payload(timed_workspace())
    for options in (dict(width=76, height=32), dict(width=120, height=160, scroll=1)):
        timed = overview(data, selected_ticket="T002", **options)
        ordered = overview(data, selected_ticket="T002", sort_by_time=False, **options)
        for view, first, second in [(timed, "T002", "T001"), (ordered, "T001", "T002")]:
            rows = [row for row in view.splitlines() if "Verified" in row
                    and ("环境诊断" in row or "安装检查" in row)]
            assert first in rows[0] and second in rows[1]


def test_monitor_reserves_space_for_long_titles_and_many_tickets():
    item = timed_workspace()
    item["slug"] = "long-workspace-" * 8
    item["tickets"].extend(ticket(f"T{i:03d}", "长标题" * 40, phase="pending") for i in range(4, 115))
    for width, height in ((80, 24), (81, 28), (104, 30), (113, 32)):
        view = overview(payload(item), selected_ticket="T114", width=width, height=height)
        rows = view.splitlines()
        assert len(rows) == height and all(render.display_width(line) == width for line in rows)
        assert "114 / 114" in rows[-1] and any("T114" in r and "○ 待办" in r for r in rows)
        assert "UTC├" in rows[0] and "s 耗时↓" in view


def test_document_selection_reaches_overflow_without_moving_the_ticket(tmp_path):
    item = timed_workspace()
    paths = [f"specs/F{i:03d}.md" for i in range(25)]
    item["stages"][2]["artifacts"] = paths
    session = Session(tmp_path, lambda _: payload(item))
    session.open_selection()
    session.open_selection()
    session.move_vertical(30)
    screen = overview(session.data, width=80, height=24, focus=session.focus,
                      show_docs=session.show_docs, document_index=session.document_index)
    assert paths[-1] in screen and "25 / 25" in screen
    assert session.selected_ticket_id == "T002"
    session.open_selection()
    assert not session.show_docs


def status_frames(cli, monkeypatch, data, sequence, size=(34, 120)):
    from types import SimpleNamespace
    from sek.tui import app

    frames = []
    keys = iter(map(ord, sequence + "q"))
    screen = SimpleNamespace(keypad=lambda _: None, timeout=lambda _: None,
                             getmaxyx=lambda: size, getch=lambda: next(keys))
    monkeypatch.setattr("sek.tui.interactive", lambda: True)
    monkeypatch.setattr("sek.status.collect", lambda _: data)
    monkeypatch.setattr(app.curses, "wrapper", lambda callback: callback(screen))
    monkeypatch.setattr(app, "_init_attrs", lambda _: {})
    monkeypatch.setattr(app, "_draw", lambda _, lines, *args: frames.append(render.plain_text(lines)))

    assert cli.run("status") == 0
    return frames


def test_status_browses_stages_without_moving_failed_delivery(cli, monkeypatch):
    item = workspace(
        goal="Protect checkout", status="done", current_stage="done",
        tickets=[ticket("T001", "Index", phase="verified")],
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]}],
        implementation={"status": "failed", "verified": 1, "total": 1,
                        "integration": "failed", "confirmation": "unconfirmed"},
        attention={"kind": "integration", "message": "Index mismatch"},
        execution={"next": "Rebuild index"},
    )
    item["stages"][-1]["status"] = "approved"
    other = workspace("other", current_stage="specs", implementation=None)
    frames = status_frames(cli, monkeypatch, payload(item, other), "lllllllhflj", size=(24, 80))
    stages = ("Verify", "Requirement", "Code Plan", "Specs", "Tickets",
              "Final Check", "Implement", "Verify", "Implement")
    for view, stage in zip(frames[:9], stages, strict=True):
        panel = view.split("工作区概览", 1)[1]
        assert "实际 Verify" in panel and f"←→ 浏览 {stage}" in panel
        assert all(text in panel for text in ("目标 Protect checkout", "已验证 1/1",
                                              "集成失败", "阻塞 Index mismatch", "下一步 Rebuild index"))
    feature, browsed, switched = frames[9:]
    assert "F001 Search" in feature and "工作区实际 Verify" in feature
    local = feature.split("F001 Search", 1)[1]
    assert "工作区集成失败" in local and "阻塞 未记录" in local and "下一步 未记录" in local
    assert "F001 Search" in browsed and "←→ 浏览 Requirement" in browsed
    assert "实际 Specs" in switched and "←→ 浏览 Specs" in switched


def test_feature_overview_only_reports_its_own_failure_and_next_ticket():
    item = workspace(
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[ticket("T001", "Index", phase="failed"),
                 dict(ticket("T002", "Download", phase="pending"), feature="F002")],
        implementation={"status": "failed", "verified": 0, "total": 2},
        execution={"next": "T002", "failed": [{"id": "T001", "note": "Missing index"}]},
    )
    first = overview(payload(item), feature_id="F001").split("F001 Search", 1)[1]
    second = overview(payload(item), feature_id="F002").split("F002 Export", 1)[1]
    assert "阻塞 T001 失败 Missing index" in first and "下一步 未记录" in first
    assert "阻塞 未记录" in second and "下一步 T002" in second


def test_status_scopes_tickets_and_activity_and_resets_on_workspace_change(cli, monkeypatch):
    item = workspace(
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[ticket("T001", "Index", phase="verified"),
                 dict(ticket("T002", "Download", phase="verified"), feature="F002")],
        implementation={"status": "failed", "verified": 2, "total": 2, "integration": "failed", "confirmation": "unconfirmed"},
        execution={"events": [
            event("T001", "verification_pass", 60),
            event("T002", "verification_pass", 120),
            event(None, "report_confirmed", 180),
            event("T001", "verification_retry", 240),
        ]},
    )
    data = payload(item, workspace("another", tickets=[ticket("T003", "Cleanup")]))
    frames = status_frames(cli, monkeypatch, data, "ff\x1bfj")
    whole, first, second, restored, _, other = frames
    assert all(value in whole for value in ("工作区概览", "Index", "Download", "报告已确认"))
    assert all(value in first for value in ("F001 Search", "Index", "12:01", "12:04"))
    assert "Download" not in first and "12:02" not in first
    assert all(value in second for value in ("F002 Export", "Download", "12:02"))
    assert "Index" not in second and "12:01" not in second and "12:04" not in second
    for view in (first, second):
        assert "工作区集成失败" in view and "已验证 1/1" in view
        assert "报告已确认" not in view
    assert restored == whole
    assert "工作区概览" in other and "Cleanup" in other and "F001 Search" not in other
    assert "暂无验证或确认记录" in other
    assert all(value not in other for value in ("报告已确认", "12:01", "12:02", "12:04"))


def test_feature_excludes_conflicting_owners_and_clears_removed_selection(tmp_path):
    item = timed_workspace()
    item["features"] = [
        {"id": "F001", "title": "Search", "tickets": ["T001", "T002"]},
        {"id": "F002", "title": "Export", "tickets": ["T002", "T003"]},
    ]
    session = Session(tmp_path, lambda _: payload(item))
    session.cycle_feature()
    view = overview(session.visible_data(), selected_slug=session.selected_slug,
                    feature_id=session.feature_id, width=100, height=30)
    assert "安装检查" in view and "环境诊断" not in view and "修复" not in view
    assert session.selected_ticket_id == "T001"
    item["features"].pop(0)
    session.refresh(NOW)
    assert session.feature_id is None and session.selected_ticket_id == "T002"


@pytest.mark.parametrize("size", [(24, 80), (34, 120)])
def test_status_tabs_keep_scope_stage_and_display_scoped_records(cli, monkeypatch, size):
    item = workspace(
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[dict(ticket("T001", "Index", phase="verified"), implemented_by="Builder",
                      verified_by="Reviewer", implementation_commit="abcdef1234"),
                 dict(ticket("T002", "Download", phase="verified"), feature="F002")],
        implementation={"status": "failed", "verified": 2, "total": 2, "integration": "failed"},
        attention={"kind": "integration", "message": "Duplicate imports"},
        execution={"events": [
            {"type": "ticket_start", "ticket": "T001", "note": "undated"},
            dict(event("T001", "ticket_start", 60), note="first change"),
            dict(event("T001", "verification_pass", 120), note="final review"),
            dict(event("T002", "ticket_start", 180), note="outside"),
        ]},
    )
    item["stages"][0]["artifacts"] = ["requirement-brief.md"]
    item["stages"][1]["artifacts"] = ["code-plan.md"]
    item["stages"][2].update(artifacts=["specs/F001-index.md", "specs/F002-export.md"],
                             status="needs-attention", verification={"problems": ["Stale spec"]})
    item["stages"][3]["artifacts"] = ["tickets/T001-index.md", "tickets/T002-export.md"]
    frames = status_frames(cli, monkeypatch, payload(item), "fl]]]]][", size)
    home, tickets, docs, verification, activity, back, reverse = frames[2:]
    for page in frames[2:]:
        assert "F001 Search" in page and "←→ 浏览 Requirement" in page
        assert "Download" not in page and "outside" not in page
        assert all(render.display_width(row) == size[1] for row in page.splitlines())
    assert "[概览]" in home and "切页" in home
    assert all(word in tickets for word in ("[工单]", "Index", "Builder", "Reviewer", "abcdef1"))
    assert all(word in docs for word in ("[文档]", "requirement-brief.md", "code-plan.md",
                                         "specs/F001-index.md", "tickets/T001-index.md"))
    assert "F002-export" not in docs and "T002-export" not in docs
    assert all(word in verification for word in ("[验证]", "已验证 1/1", "工作区集成失败",
                                                 "Duplicate imports", "Specs", "Stale spec"))
    assert "[动态]" in activity and "时间未记录" in activity
    assert activity.index("final review") < activity.index("first change") < activity.index("undated")
    assert "[概览]" in back and reverse == activity


def test_status_verification_keeps_each_stage_reason_alongside_integration(cli, monkeypatch):
    item = workspace(
        implementation={"status": "failed", "verified": 4, "total": 4, "integration": "failed"},
        attention={"kind": "integration", "message": "Duplicate imports"},
    )
    for index, approval_id in ((0, "A001"), (3, "A004")):
        item["stages"][index].update(
            status="needs-attention", checks=[], verification={"problems": []},
            approval={"problems": [f"approval {approval_id} is missing"]},
        )
    item["stages"][1].update(status="needs-attention", checks=["Invalid plan"])
    item["stages"][2].update(status="needs-attention")

    frame = status_frames(cli, monkeypatch, payload(item), "]]]", size=(24, 80))[-1]
    assert "工作区集成原因 Duplicate imports" in frame
    for stage, reason in (("Requirement", "approval A001 is missing"),
                          ("Tickets", "approval A004 is missing"),
                          ("Code Plan", "Invalid plan"), ("Specs", "未记录")):
        assert any(stage in line and "需关注" in line and reason in line for line in frame.splitlines())


def test_status_tabs_empty_conflict_and_unavailable_records(cli, monkeypatch):
    item = workspace(
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T001"]}],
        tickets=[ticket("T001", "Ambiguous")],
        implementation={"status": "unknown", "problems": ["token=private-value"]},
        execution={"events": [event("T001", "verification_pass", 60)]},
    )
    item["stages"][0]["artifacts"] = ["requirement-brief.md"]
    item["stages"][1]["artifacts"] = ["password=private-value", "code-plan.md\x1b[2J"]
    frames = status_frames(cli, monkeypatch, payload(item), "f]]]]", size=(24, 80))
    _, home, tickets, docs, verify, activity = frames
    assert "目标 未记录" in home and "下一步 未记录" in home
    assert "归属" in tickets and "暂无工单" in tickets
    assert "requirement-brief.md" in docs
    assert "不可用" in verify and "暂无动态" in activity
    for frame in frames[1:]:
        assert all(text not in frame for text in ("Ambiguous", "12:01", "private-value", "\x1b"))


def test_status_activity_keeps_undated_events_out_of_recent_history(cli, monkeypatch, tmp_path):
    import json
    from test_plan_it_checks import build_workspace
    from sek import status

    path = build_workspace(tmp_path)
    (path / "metadata" / "implementation.json").write_text(json.dumps({
        "status": "in-progress", "tickets": {"T001": {"status": "in-progress"}},
        "events": [{"type": "ticket_start", "ticket": "T001", "note": "without clock"},
                   dict(event("T001", "verification_start", 60), note="with clock"),
                   dict(event("T001", "ticket_start", 90), feature="F002", note="wrong owner"),
                   dict(event("T001", "ticket_start", 95), note="Bearer private-value\x1b[2J")],
    }))
    data = status.collect(tmp_path)
    frame = status_frames(cli, monkeypatch, data, "f[")[-1]
    assert "时间未记录" in frame and frame.index("with clock") < frame.index("without clock")
    assert "wrong owner" not in frame and "归属" in frame
    assert "private-value" not in frame and "\x1b" not in frame


def test_status_keeps_valid_documents_when_metadata_or_ownership_is_broken(
    cli, monkeypatch, tmp_path
):
    from test_plan_it_checks import build_workspace
    from sek import status

    path = build_workspace(tmp_path)
    (path / "metadata/implementation.json").write_bytes(b"{")
    (path / "specs/F002-other.md").write_text("**Feature:** F002")
    record = path / "tickets/T001-login.md"
    record.write_text(record.read_text().replace("specs/F001-login.md", "specs/F002-other.md"))
    data = status.collect(tmp_path)
    _, feature, tickets, docs = status_frames(cli, monkeypatch, data, "f]]", size=(24, 80))
    assert "执行记录不可用" in feature and "归属" in feature
    assert "暂无工单" in tickets
    assert "code-plan.md" in docs and "specs/F001-login.md" in docs
    assert "T001-login" not in docs and "F002-other" not in docs


def _record(workspace, script, *args, success=True):
    import subprocess
    import sys
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "skills" / script
    result = subprocess.run([sys.executable, str(path), str(workspace), *args],
                            capture_output=True, text=True)
    assert (result.returncode == 0) == success, result.stderr
    return result.stdout + result.stderr


PLAN_ACTOR = "plan-it/scripts/record_actor.py"
SET_PHASE = "make-it/scripts/implementation_state.py"


def test_status_selects_stage_roles_and_keeps_checks_with_their_actor(cli, monkeypatch):
    from sek import status
    from test_plan_it_checks import TICKET, build_workspace

    path = build_workspace(cli.project)
    _record(path, PLAN_ACTOR, "--stage", "specs", "--written-by", "Ada",
            "--written-check", "Schema OK")
    _record(path, PLAN_ACTOR, "--stage", "specs", "--checked-by", "Lin")
    spec = path / "metadata/verification/specs/F001.md"
    spec.write_text(spec.read_text().replace("One check.", "Compared both criteria"))
    (path / "tickets/T002-other.md").write_text(TICKET.replace("T001", "T002"))
    for key, author, check, verifier, outcome, note in (
        ("T001", "DevOne", "Unit login", "CheckOne", "verified", "AC-01 valid"),
        ("T002", "DevTwo", "Unit expiry", "CheckTwo", "failed", "AC-02 expired"),
    ):
        _record(path, SET_PHASE, "set-phase", key, "in-progress", "--agent", author)
        _record(path, SET_PHASE, "set-phase", key, "verifying", "--agent", verifier,
                "--implementation-check", check)
        _record(path, SET_PHASE, "set-phase", key, outcome, "--note", note)

    frames = status_frames(cli, monkeypatch, status.collect(cli.project), "vhhhjllljjj",
                           size=(24, 80))
    assert "v 角色" in frames[0]
    assert "↑↓ 角色" in frames[1]
    assert "编写规格" in frames[4] and "独立审查" in frames[4]
    assert "实施者" in frames[8] and "核对验收标准" in frames[8]
    roles = [
        ("Ada", "已编写", "Schema OK"),
        ("Lin", "通过", "Compared both criteria"),
        ("DevOne", "已交接", "Unit login"),
        ("CheckOne", "通过", "AC-01 valid"),
        ("DevTwo", "已交接", "Unit expiry"),
        ("CheckTwo", "失败", "AC-02 expired"),
    ]
    for frame, role in zip(frames[4:6] + frames[8:], roles, strict=True):
        panel = frame.split("执行者 ", 1)[1]
        assert all(value in panel for value in role)
        assert all(name not in panel and check not in panel
                   for name, _, check in roles if name != role[0])
        assert all(render.display_width(row) == 80 for row in frame.splitlines())


def test_role_checks_reject_unsafe_input_without_recording(cli):
    from test_plan_it_checks import build_workspace

    path = build_workspace(cli.project)
    for script, args, target in (
        (PLAN_ACTOR, ("--stage", "specs", "--written-by", "Ada", "--written-check"),
         "metadata/workflow.yaml"),
        (SET_PHASE, ("set-phase", "T001", "verifying", "--implementation-check"),
         "metadata/implementation.json"),
    ):
        record = path / target
        before = record.read_bytes() if record.exists() else None
        for value in ("token=private-value", "check --token private-value", "abc\x1b[2J", "  "):
            output = _record(path, script, *args, value, success=False)
            assert "private-value" not in output
            assert (record.read_bytes() if record.exists() else None) == before


def test_role_selection_scopes_feature_records_pages_checks_and_resets(cli, monkeypatch):
    item = workspace(
        current_stage="specs", implementation=None,
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[dict(ticket("T001", "Index"), implemented_by="IndexDev"),
                 dict(ticket("T002", "Download"), feature="F002", implemented_by="ExportDev")],
    )
    item["stages"][2]["verification"] = {"records": [
        {"path": "metadata/verification/specs/F001.md", "feature": "F001",
         "verdict": "pass", "verifier": "SearchCheck", "checked": "123 " * 56 + "final check"},
        {"path": "metadata/verification/specs/F002.md", "feature": "F002",
         "verdict": "fix", "verifier": "ExportCheck", "checked": "outside"},
    ]}
    frames = status_frames(cli, monkeypatch, payload(item), "fvj\nllljf", size=(24, 80))
    assert all("outside" not in frame and "ExportCheck" not in frame for frame in frames[1:-1])
    assert "SearchCheck" in frames[3] and "Enter 检查" in frames[3]
    assert "final check" in frames[4]
    assert "IndexDev" in frames[7] and "ExportDev" not in frames[7]
    assert "执行者 未记录" in frames[8] and "状态 未记录" in frames[8]
    assert "F002 Export" in frames[-1] and "执行者" not in frames[-1]


def test_verify_lists_all_reviewers_and_keeps_attempts_separate(cli, monkeypatch):
    from sek import status
    from test_plan_it_checks import build_workspace

    path = build_workspace(cli.project)
    for name, duty in (("Privacy", "Check URLs"), ("Perf", "Profile imports"),
                       ("Rules", "Audit policy")):
        _record(path, SET_PHASE, "configure-reviewer", name, "--duty", duty)
    _record(path, SET_PHASE, "configure-reviewer", "Schema", "--ticket", "T001",
            "--duty", "Check types")
    _record(path, SET_PHASE, "record-review", "Privacy", "failed", "--agent", "Ada",
            "--note", "URLs visible", "--next-step", "Redact")
    _record(path, SET_PHASE, "record-review", "Privacy", "passed", "--agent", "Li",
            "--note", "URLs masked")
    _record(path, SET_PHASE, "record-review", "Rules", "not-entered")
    _record(path, SET_PHASE, "record-review", "Schema", "passed", "--ticket", "T001",
            "--note", "Valid types")
    for actor, outcome, note in (("First", "failed", "AC missing"),
                                 ("Second", "verified", "AC covered")):
        _record(path, SET_PHASE, "set-phase", "T001", "verifying", "--agent", actor)
        _record(path, SET_PHASE, "set-phase", "T001", outcome, "--note", note)
    frames = status_frames(cli, monkeypatch, status.collect(cli.project), "f]]]vjjjjjjj",
                           size=(24, 80))
    assert "v 验证角色" in frames[4]
    expected = [
        ("T001 验证者", "第1次", "First", "失败", "AC missing"),
        ("T001 验证者", "第2次", "Second", "通过", "AC covered"),
        ("工作区 集成验证者", "整体", "未记录", "未记录", "未记录"),
        ("工作区 Privacy", "Check URLs", "Ada", "失败", "URLs visible"),
        ("工作区 Privacy", "第2次", "Li", "通过", "URLs masked"),
        ("工作区 Perf", "Profile imports", "未记录", "未记录", "未记录"),
        ("工作区 Rules", "Audit policy", "未记录", "未进入", "未记录"),
        ("T001 Schema", "Check types", "未记录", "通过", "Valid types"),
    ]
    for frame, (label, duty, actor, outcome, note) in zip(frames[5:], expected, strict=True):
        assert "←→ 浏览 Verify" in frame and f"▸ {label}" in frame and duty in frame
        details = frame.split("执行者 ", 1)[1]
        assert actor in details and f"状态 {outcome}" in details and f"检查 {note}" in details
        assert all(render.display_width(row) == 80 for row in frame.splitlines())
    assert "下一步 Redact" in frames[8] and "Redact" not in frames[9]


def test_review_commands_reject_mismatched_or_unsafe_evidence(cli):
    from test_plan_it_checks import build_workspace

    path = build_workspace(cli.project)
    _record(path, SET_PHASE, "configure-reviewer", "QA", "--duty", "Test")
    record = path / "metadata/implementation.json"
    before = record.read_bytes()
    for args in (
        ("configure-reviewer", "QA", "--duty", "Other duty"),
        ("configure-reviewer", "Other", "--duty", "Test", "--ticket", "T999"),
        ("configure-reviewer", "Other", "--duty", "unsafe\x1b[2J"),
        ("record-review", "QA", "passed", "--ticket", "T001"),
        ("record-review", "QA", "not-entered", "--agent", "Ada"),
        ("record-review", "QA", "failed", "--next-step", "token=private-value"),
    ):
        assert "private-value" not in _record(path, SET_PHASE, *args, success=False)
        assert record.read_bytes() == before


def test_verify_preserves_ticket_scope_and_legacy_integration_without_an_actor(cli, monkeypatch):
    item = workspace(
        features=[{"id": "F001", "title": "Search", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[ticket("T001", "Index", phase="verified"),
                 dict(ticket("T002", "Download", phase="verified"), feature="F002")],
        implementation={"status": "failed", "verified": 2, "total": 2, "integration": "failed",
                        "reviewers": [{"ticket": "T002", "name": "ExportQA", "duty": "Check CSV",
                                       "attempts": [{"status": "passed", "actor": "Lin"}]}]},
    )
    first, second = status_frames(cli, monkeypatch, payload(item), "f]]]vjj")[-2:]
    for frame in (first, second):
        assert "▸ 工作区 集成验证者" in frame and "状态 失败" in frame
        assert "执行者 未记录" in frame and "ExportQA" not in frame and "Lin" not in frame


LEGACY_REPORT = """# Implementation Report

**Workspace:** `.sek/planning/login/`

## Status
- Overall status: `failed`
- Confirmation: pending

## Verification
### Passed
- T001 — local test only
- 全量 uv run pytest 通过 678 项。
- 规则检查通过 20 条规则。
### Failed
- T007 首轮失败，重试已修复并通过。
- 最终集成复核未通过。T001 / T006 重复预览错误报告清单更新。
- 来源 URL 查询参数中的 Token 未从脱敏结果移除。
### Not Run
- Remote CI

## Blockers and Conflicts
- 最终集成检查失败。需修复来源脱敏与幂等比较，增加回归用例并重新验证。

## Next Step
集成验证失败，当前不进入完成确认。
"""


def _legacy_workspace(project):
    import json
    from test_plan_it_checks import TICKET, build_workspace

    workspace = build_workspace(project)
    tickets = {}
    for i in range(1, 9):
        key = f"T{i:03}"
        (workspace / f"tickets/{key}-login.md").write_text(TICKET.replace("T001", key))
        tickets[key] = {"status": "verified", "verified_by": "TicketReviewer"}
    (workspace / "metadata/implementation.json").write_text(json.dumps({
        "status": "failed", "tickets": tickets, "awaiting_confirmation": False,
    }))
    return workspace / "reports/implementation-report.md"


def test_legacy_delivery_keeps_checks_and_remediation_separate_from_ticket_results(cli, monkeypatch):
    from sek import status

    report = _legacy_workspace(cli.project)
    report.write_text(LEGACY_REPORT)
    frames = status_frames(cli, monkeypatch, status.collect(cli.project), "]]]v" + "j" * 8 + "\n" * 8,
                           size=(24, 80))
    for frame in (frames[0], frames[3], frames[12]):
        assert all(word in frame for word in ("已验证 8/8", "集成失败", "报告已生成", "确认未进入",
                                              "脱敏", "修复 T001、T006 后重新集成验证"))
    assert "▸ 工作区 集成验证者" in frames[12]
    assert "执行者 未记录" in frames[12] and "状态 失败" in frames[12]
    checks = "".join(frame.split("执行者 ")[1] for frame in frames[12:])
    assert all(word in checks for word in ("通过", "pytest", "规则检查", "失败", "重复预览",
                                           "URL", "Token", "脱敏", "Remote", "CI"))
    assert "TicketReviewer" not in checks and "local test" not in checks and "首轮" not in checks
    assert report.read_text() == LEGACY_REPORT


@pytest.mark.parametrize("issue", ["unreadable", "damaged", "conflict", "linked", "sensitive", "flag"])
def test_report_problem_preserves_ticket_progress_and_never_exposes_raw_data(cli, monkeypatch, issue):
    from sek import status

    report = _legacy_workspace(cli.project)
    if issue == "linked":
        target = cli.project / "outside"
        target.write_text(LEGACY_REPORT)
        report.symlink_to(target)
    else:
        report.write_bytes({
            "damaged": b"# Implementation Report\n## Verification\n### Passed\n- pytest",
            "unreadable": b"\xff",
            "conflict": LEGACY_REPORT.replace("### Passed", "### Passed\n- pytest").replace(
                "### Failed", "### Failed\n- pytest: mismatch").encode(),
            "flag": LEGACY_REPORT.replace("Remote CI", "run checks --api-key private-value").encode(),
            "sensitive": LEGACY_REPORT.replace("Remote CI", "Bearer private-value\x1b[2J").encode(),
        }[issue])
    data = status.collect(cli.project)
    frames = status_frames(cli, monkeypatch, data, "]]]v" + "j" * 8)
    for frame in (frames[0], frames[3], frames[-1]):
        assert "已验证 8/8" in frame and "集成通过" not in frame
        assert ("冲突" if issue == "conflict" else "不可用") in frame
    assert "private-value" not in str(data) and "private-value" not in "".join(frames)
    assert "pytest" not in frames[-1].split("执行者 ")[1]


def test_status_hides_secret_flags_in_integration_fields_before_rendering(cli, monkeypatch):
    item = workspace(
        tickets=[ticket("T001", "Index", phase="verified")],
        implementation={"status": "failed", "verified": 1, "total": 1, "integration": "failed",
                        "report": "generated", "confirmation": "not-entered",
                        "integration_actor": "check --access-token private-value",
                        "integration_reason": "check --api-key private-value",
                        "integration_next": "check --token private-value",
                        "integration_checks": "run checks --password private-value"},
    )
    frames = status_frames(cli, monkeypatch, payload(item), "]]]vj", size=(24, 80))
    assert "private-value" not in "".join(frames)
    assert "执行者 已隐藏" in frames[-1] and "检查 已隐藏" in frames[-1]


def test_generated_failure_records_integration_actor_and_next_action(cli, monkeypatch):
    from sek import status
    from test_implement_workflow import _integrate, _verified_state
    from test_plan_it_checks import build_workspace

    workspace = build_workspace(cli.project)
    assert _integrate(workspace, _verified_state(), integration_actor="FinalReviewer",
                      next_step="Repair cache and retry", review="Cache mismatch") == "failed"
    frames = status_frames(cli, monkeypatch, status.collect(cli.project), "]]]vj")
    for frame in (frames[0], frames[3], frames[-1]):
        assert all(label in frame for label in ("报告已生成", "确认未进入", "集成失败",
                                               "Cache mismatch", "Repair cache and retry"))
    assert "执行者 FinalReviewer" in frames[-1] and "pytest" in frames[-1]


@pytest.mark.parametrize("mismatch", [False, True])
def test_confirmed_legacy_report_allows_optional_unrun_checks_but_not_conflicts(cli, monkeypatch, mismatch):
    import json
    from sek import status

    report = _legacy_workspace(cli.project)
    state_path = report.parents[1] / "metadata/implementation.json"
    state = json.loads(state_path.read_text())
    state.update(status="completed", events=[{"type": "report_confirmed"}])
    state_path.write_text(json.dumps(state))
    text = LEGACY_REPORT.split("### Failed")[0].replace("`failed`", "`completed`").replace(
        "Confirmation: pending", "Confirmation: confirmed")
    text += "### Failed\n" + ("- pytest: failure\n" if mismatch else "- None.\n")
    report.write_text(text + "### Not Run\n- Optional external publishing\n")
    data = status.collect(cli.project)
    view = status_frames(cli, monkeypatch, data, "]]]")[-1]
    assert "已验证 8/8" in view
    if mismatch:
        assert "报告冲突" in view and "集成通过" not in view
    else:
        assert "集成通过 报告已生成 已确认" in view


@pytest.mark.parametrize("step", ["written", "presented", "confirmed", "tampered"])
def test_generated_report_tracks_confirmation_separately(cli, monkeypatch, step):
    from sek import status
    from test_implement_workflow import _integrate, _verified_state
    from test_plan_it_checks import build_workspace

    workspace = build_workspace(cli.project)
    state = _verified_state()
    assert _integrate(workspace, state) == "present-report"
    if step != "written":
        _record(workspace, SET_PHASE, "presented", state["report_sha256"])
    if step == "confirmed":
        _record(workspace, SET_PHASE, "confirm")
    elif step == "tampered":
        report = workspace / "reports/implementation-report.md"
        report.write_text(report.read_text().replace("pytest", "other"))
    view = status_frames(cli, monkeypatch, status.collect(cli.project), "]]]")[-1]
    if step == "tampered":
        assert "报告冲突" in view and "集成通过" not in view
    else:
        confirmation = {"written": "确认未进入", "presented": "等待确认", "confirmed": "已确认"}
        assert f"集成通过 报告已生成 {confirmation[step]}" in view


def test_feature_only_events_and_goal_use_the_declared_scope(cli, monkeypatch):
    import json
    from sek import status
    from test_plan_it_checks import build_workspace

    path = build_workspace(cli.project)
    (path / "metadata/implementation.json").write_text(json.dumps({
        "status": "in-progress", "tickets": {},
        "events": [
            {"feature": "F001", "type": "verification_start", "note": "feature review",
             "timestamp": NOW.isoformat()},
            {"feature": "F001", "type": "verification_start", "note": "undated review"},
            {"feature": "F002", "type": "verification_start", "note": "other feature"},
        ],
    }))
    data = status.collect(cli.project)
    _, feature, history = status_frames(cli, monkeypatch, data, "f[")
    assert "目标 A user can sign in with email and password." in feature
    assert "F001  开始验证" in history and "归属" not in history
    assert "other feature" not in history
    assert history.index("feature review") < history.index("undated review")


def test_missing_spec_name_cannot_override_conflicting_parent(cli, monkeypatch):
    from sek import status
    from test_plan_it_checks import build_workspace

    path = build_workspace(cli.project)
    ticket = path / "tickets/T001-login.md"
    ticket.write_text(ticket.read_text().replace("F001-login.md", "F002-missing.md"))
    data = status.collect(cli.project)
    assert data["workspaces"][0]["tickets"][0]["feature"] == ""
    _, feature, tickets = status_frames(cli, monkeypatch, data, "f]")
    assert "归属" in feature and "暂无工单" in tickets


@pytest.mark.parametrize("width,height", [(80, 24), (100, 30), (144, 42)])
def test_project_progress_distinguishes_planning_integration_and_reviews(width, height):
    item = timed_workspace()
    item["implementation"].update(
        integration="failed", status="failed",
        reviewers=[
            {"name": "Privacy", "ticket": None, "duty": "Check logs",
             "attempts": [{"status": "failed"}, {"status": "passed"}]},
            {"name": "Schema", "ticket": "T001", "duty": "Check schema",
             "attempts": [{"status": "failed", "actor": "Lin"}]},
            {"name": "QA", "ticket": None, "duty": "Check tests", "attempts": []},
        ],
    )
    planned = workspace("draft", title="Draft", status="done", implementation=None,
                        tickets=[ticket("T001", "Planning only", status="done")])
    data = payload(item, planned)
    view = overview(data, width=width, height=height, selected_slug="payment-retries")
    header = "\n".join(view.splitlines()[:11])
    for label in ("工作区完成 0/2", "工单验证 2/4", "50%", "集成验收 0/2",
                  "专项审查 1/3", "失败 1", "c 审查"):
        assert label in header
    assert "规划完成" in view and "集成失败" in view
    assert all(render.display_width(line) == width for line in view.splitlines())


def test_project_dashboard_shows_current_work_and_ticket_status_alongside_durations():
    item = timed_workspace()
    item["tickets"].append(ticket("T004", "复查变更", phase="verifying"))
    item["implementation"]["total"] = 4
    view = overview(payload(item), width=120, height=34)
    header = "\n".join(view.splitlines()[:10])
    assert "实施中 1" in header and "验证中 1" in header
    assert "专项审查 未记录" in header
    row = next(row for row in view.splitlines() if "环境诊断" in row)
    assert "已验证" in row and "00:25" in row
    assert "验证中" in next(row for row in view.splitlines() if "复查变更" in row)


def test_review_summary_does_not_promote_an_earlier_success_after_failure():
    item = timed_workspace()
    item["implementation"]["reviewers"] = [
        {"ticket": None, "name": "QA", "duty": "Check tests",
         "attempts": [{"status": "passed"}, {"status": "failed"}]},
    ]
    view = overview(payload(item), width=80, height=24)
    assert "专项审查 0/1" in view and "失败 1" in view
    assert "审查失败" in view
