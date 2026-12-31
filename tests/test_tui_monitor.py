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
