"""Exercise the review shortcut through the interactive status command."""

import pytest

from test_tui_dashboard import payload, ticket, workspace
from test_tui_monitor import status_frames


@pytest.mark.parametrize("close", ["c", "\x1b"])
def test_review_opens_current_failure_and_restores_the_overview(cli, monkeypatch, close):
    item = workspace(
        tickets=[
            dict(ticket("T001", "Index", phase="verified"), verification_attempts=[
                {"status": "failed", "actor": "Old"}, {"status": "passed", "actor": "New"}
            ]),
            ticket("T002", "Export", phase="verifying"),
        ],
        implementation={"status": "in-progress", "verified": 1, "total": 2, "reviewers": [
            {"name": "Types", "duty": "Schema", "ticket": None, "attempts": [
                {"status": "failed"}, {"status": "passed"}
            ]},
            {"name": "Load", "duty": "Latency", "ticket": "T002", "attempts": [
                {"status": "failed", "actor": "Sam", "note": "Timeout"}
            ]},
        ]},
    )
    frames = status_frames(cli, monkeypatch, payload(item), "lckh" + close, (24, 80))
    assert "▸ T002 Load" in frames[2] and "执行者 Sam" in frames[2]
    assert "状态 失败" in frames[2] and "检查 Timeout" in frames[2]
    assert "▸ 工作区 Types" in frames[3] and "状态 通过" in frames[3]
    assert "←→ 浏览 Implement" in frames[4]
    assert "执行者 " not in frames[-1] and "Index" in frames[-1]


def test_review_follows_feature_scope_and_prioritizes_conflicts(cli, monkeypatch):
    item = workspace(
        features=[{"id": "F001", "title": "Index", "tickets": ["T001"]},
                  {"id": "F002", "title": "Export", "tickets": ["T002"]}],
        tickets=[
            dict(ticket("T001", "Index", phase="verifying"), verified_by="Active",
                 verification_attempts=[{"status": "failed", "actor": "Old"}]),
            dict(ticket("T002", "Export", phase="verified"), feature="F002",
                 verification_conflict=True),
        ],
    )
    _, conflict, feature, active, back = status_frames(cli, monkeypatch, payload(item), "cfcc")
    assert "▸ T002 验证者" in conflict and "状态 记录冲突" in conflict
    assert "F001 Index" in feature and "F001 Index" in back
    assert "▸ T001 验证者" in active and "执行者 Active" in active and "状态 验证中" in active
    assert "T002 验证者" not in active


def test_review_selects_integration_after_a_successful_retry(cli, monkeypatch):
    item = workspace(
        tickets=[dict(ticket("T001", "Index", phase="verified"), verification_attempts=[
            {"status": "failed"}, {"status": "passed"}
        ])],
        implementation={"status": "completed", "verified": 1, "total": 1,
                        "integration": "passed", "integration_actor": "Final"},
    )
    frames = status_frames(cli, monkeypatch, payload(item), "]c")
    assert "▸ 工作区 集成验证者" in frames[-1] and "执行者 Final" in frames[-1]
    assert "状态 通过" in frames[-1]


@pytest.mark.parametrize("result,report,label", [
    ("failed", "generated", "失败"), ("unknown", "conflict", "记录冲突"),
])
def test_review_prioritizes_integration_problems_over_active_checks(
    cli, monkeypatch, result, report, label
):
    item = workspace(
        tickets=[ticket("T001", "Index", phase="verifying")],
        implementation={"status": "failed", "verified": 0, "total": 1,
                        "integration": result, "report": report},
    )
    frame = status_frames(cli, monkeypatch, payload(item), "c")[-1]
    assert "▸ 工作区 集成验证者" in frame and f"状态 {label}" in frame


@pytest.mark.parametrize("sequence,size", [("c", (24, 79)), ("1c", (34, 120))])
def test_review_shortcut_only_acts_on_full_dashboard(cli, monkeypatch, sequence, size):
    frames = status_frames(cli, monkeypatch, payload(workspace()), sequence, size)
    assert "执行者 " not in frames[-1] and "←→ 浏览 Verify" not in frames[-1]


def test_review_shows_planning_feedback_before_implementation(cli, monkeypatch):
    item = workspace(implementation=None, current_stage="specs")
    item["stages"][2]["verification"] = {"records": [{
        "path": "metadata/verification/specs/F001.md",
        "verifier": "Alex", "verdict": "fix", "findings": "Missing limit",
    }]}
    _, review, back = status_frames(cli, monkeypatch, payload(item), "cc", size=(24, 80))
    assert "执行者 Alex" in review and "状态 需修复" in review and "Missing limit" in review
    assert "集成验证者" not in review and "执行者" not in back


@pytest.mark.parametrize("size", [(24, 80), (36, 124)])
def test_selected_ticket_shows_check_and_opens_its_own_attempts(cli, monkeypatch, size):
    first = dict(ticket("T001", "登录", phase="failed"), implementation_note="Other failure")
    second = dict(ticket("T002", "环境诊断", phase="verified"), verified_by="verify7b",
                  verification_attempts=[
                      {"status": "failed", "actor": "verify7", "note": "未识别缺失规则"},
                      {"status": "passed", "actor": "verify7b", "note": "AC-03 缺失规则已识别"},
                  ], acceptance_criteria=["AC-04 重复诊断无副作用", "AC-03 报告缓存异常"])
    item = workspace(tickets=[first, second])
    frames = status_frames(cli, monkeypatch, payload(item), "]je" + "\n" * 5 + "k", size)
    assert "实际检查 AC-03 缺失规则已识别" in frames[2]
    assert "e 验证详情" in frames[2]
    current = frames[3]
    assert "执行者 verify7b" in current and "验证对象 T002 环境诊断" in current
    assert "实际检查 AC-03 缺失规则已识别" in current
    pages = "".join(frame.split("执行者 ", 1)[1] for frame in frames[3:-1])
    assert pages.index("验收目标 AC-03 报告缓存异常") < pages.index("验收目标 AC-04 重复诊断无副作用")
    assert "上轮失败 未识别缺失规则" in current
    assert "Other failure" not in pages
    assert "执行者 verify7 " in frames[-1] and "实际检查 未识别缺失规则" in frames[-1]
    assert "缺失规则已识别" not in frames[-1] and "上轮失败" not in frames[-1]


def test_verifier_with_no_recorded_checks_does_not_inherit_plans_or_builder_checks(cli, monkeypatch):
    item = workspace(tickets=[dict(ticket("T001", "关联工单", phase="verified"),
                                   verified_by="verify1b", implementation_check="Builder only",
                                   acceptance_criteria=["AC-01 只显示本项目", "AC-02 token=private-value"])])
    home, review = status_frames(cli, monkeypatch, payload(item), "e")
    for view in (home, review):
        assert "实际检查 未记录" in view
        assert "Builder only" not in view and "private-value" not in view
    assert "验收目标" in review and "AC-01 只显示本项目" in review
    assert "AC-01" not in review.split("实际检查 未记录")[0]


def test_old_script_shows_ticket_scope_as_goal_and_its_recorded_verdict(cli, monkeypatch):
    item = workspace(tickets=[dict(ticket("T001", "Login", phase="verified", scope="Reject expired links"),
                                   verified_by="Verifier", implementation_note="Expired link returned 403")])
    home, review = status_frames(cli, monkeypatch, payload(item), "e")
    assert "实际检查 Expired link returned 403" in home
    assert "实际检查 Expired link returned 403" in review
    assert "计划范围 Reject expired links" in review
