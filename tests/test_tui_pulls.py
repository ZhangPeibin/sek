"""Exercise the PR panel through the interactive status command with no network."""

import json
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta

import pytest

from conftest import git
from sek import status
from sek.pull_request import PullRequest, PullRequestError
from sek.tui import pulls, render
from test_plan_it_checks import build_workspace
from test_tui_dashboard import NOW, payload, ticket, workspace
from test_tui_monitor import status_frames


HEAD = "a1b2c3d" + "0" * 33
PR = PullRequest("open", HEAD, (("tests", "passed"), ("lint", "passed")), "none", True)


def linked(slug="app", ref="PR #42"):
    return workspace(
        slug, tickets=[dict(ticket("T001", "Sign in", phase="verified"),
                            implemented_by="A / one", verified_by="B / two")],
        implementation={"status": "in-progress", "verified": 1, "total": 1,
                        "integration": "passed", "confirmation": "awaiting", "report": "generated",
                        "integration_next": f"请确认报告并审查 {ref}",
                        "integration_checks": f"通过 a1b2c3d 全量 107 项通过  通过 {ref}"},
    )


@pytest.fixture
def github(cli, monkeypatch):
    git(["init"], cli.project)
    git(["remote", "add", "origin", "git@github.com:org/app.git"], cli.project)
    requests = []

    class Immediate:
        def __init__(self, *, target, args, daemon):
            self.run = lambda: target(*args)

        def start(self):
            self.run()

    def fetch(repository, number):
        requests.append((repository, number))
        return PR

    monkeypatch.delenv("SEK_GITHUB_OFFLINE", raising=False)
    monkeypatch.setattr(pulls, "Thread", Immediate)
    monkeypatch.setattr(pulls, "fetch_pull_request", fetch)
    return requests


@pytest.mark.parametrize("size", [(24, 80), (37, 124)])
def test_overview_and_pull_panel_keep_local_verification_separate(cli, monkeypatch, github, size):
    data = payload(linked())
    original = deepcopy(data)
    loading, home, panel, back, review = status_frames(cli, monkeypatch, data, " ppc", size)
    assert "正在读取 GitHub" in loading and "CI 2/2" not in loading
    assert "PR #42" in home and "CI 2/2" in home and "p 详情" in home
    for value in ("org/app", "开放 · a1b2c3d", "开发完成 1/1", "独立验证 1/1", "全量 107 项通过",
                  "GitHub CI 2/2", "tests", "lint", "尚未合并", "暂无结论", "需人工审查", "等待确认"):
        assert value in panel
    assert "工作区概览" in back and "审查明细" in review and "GitHub CI" not in review
    for frame in (home, panel):
        assert len(frame.splitlines()) == size[0]
        assert all(render.display_width(row) == size[1] for row in frame.splitlines())
    assert data == original and github == [("org/app", 42)]


def test_failed_checks_scroll_and_refresh_does_not_keep_old_success(cli, monkeypatch, github):
    checks = (("token=hidden-value", "skipped"), ("long job", "pending"), ("build", "failed"))
    results = iter([PR, replace(PR, checks=checks, review="changes_requested")])
    monkeypatch.setattr(pulls, "fetch_pull_request", lambda *_: next(results))
    _, first, loading, panel, _, last = status_frames(cli, monkeypatch, payload(linked()), "pr jj", (24, 80))
    assert "CI 2/2" in first and "CI 2/2" not in loading
    assert "要求修改" in panel and "CI 0/3 ! 失败" in panel and "▸ build" in panel
    assert "进行中" in last and "跳过" in last and "3 / 3" in last
    assert "hidden-value" not in last and "CI 2/2" not in last


def test_unlinked_ambiguous_and_session_override_are_workspace_scoped(cli, monkeypatch, github):
    data = payload(linked("app", "PR #42 / PR #9"), linked("web", "issue #1"))
    frames = status_frames(cli, monkeypatch, data, ":pr 9\n \x1bjpk", (24, 80))
    assert "多个 PR" in frames[0]
    assert "GitHub PR #9" in frames[-5] and "CI 2/2" in frames[-5]
    assert "p 详情" in frames[-4]
    assert "当前工作区未关联 PR" in frames[-1] and "CI 2/2" not in frames[-1]
    assert github == [("org/app", 9)]


@pytest.mark.parametrize("ref", ["issue #9", "PR #0", "PR #1234567890", "PR #8abc", "PR #42 或 PR #7"])
def test_no_fetch_for_unclear_reference_or_invalid_command(cli, monkeypatch, github, ref):
    frames = status_frames(cli, monkeypatch, payload(linked(ref=ref)), ":pr ../3\np")
    assert "用法" in frames[-2] and ":pr 编号" in frames[-1]
    assert not github


def test_offline_mode_and_compact_screen_never_request_github(cli, monkeypatch, github):
    status_frames(cli, monkeypatch, payload(linked()), "pr", (24, 79))
    monkeypatch.setenv("SEK_GITHUB_OFFLINE", "1")
    panel = status_frames(cli, monkeypatch, payload(linked()), "pr")[-1]
    assert "离线模式" in panel and "独立验证 1/1" in panel
    assert not github


def test_github_failure_preserves_local_state_and_redacts_details(cli, monkeypatch, github):
    def unavailable(*args):
        raise PullRequestError("token=hidden-value")

    monkeypatch.setattr(pulls, "fetch_pull_request", unavailable)
    item = linked()
    item["tickets"][0]["verified_by"] = "A / other"
    panel = status_frames(cli, monkeypatch, payload(item), "p")[-1]
    assert "GitHub 暂不可用" in panel and "独立验证 0/1" in panel
    assert "全量 107 项通过" in panel and "hidden-value" not in panel and "CI 2/2" not in panel


@pytest.mark.parametrize("remote,expected", [
    ("https://github.com/org/app", "org/app"), ("ssh://git@github.com/org/app.git", "org/app"),
    ("https://github.com.bad/org/app", None), ("https://secret@github.com/org/app", None),
    ("git@github.com:org/../app", None), ("file:///tmp/app", None),
])
def test_only_support_unambiguous_github_origins(cli, github, remote, expected):
    git(["remote", "set-url", "origin", remote], cli.project)
    assert pulls._repository(cli.project) == expected


def test_late_response_never_appears_under_another_pr(cli, github):
    monitor = pulls.PullMonitor(cli.project)
    first = monitor.view(linked(), None, NOW, refresh=False)
    second = monitor.view(linked("web", "PR #7"), None, NOW, refresh=False)
    cached = monitor.view(linked(), None, NOW + timedelta(minutes=2), refresh=False)
    expired = monitor.view(linked(), None, NOW + timedelta(minutes=6), refresh=False)
    assert first.number == 42 and second.number == 7 and not second.pull
    assert cached.pull == PR and expired.pull is None
    assert github == [("org/app", 42), ("org/app", 7), ("org/app", 42)]


def test_snapshot_that_arrives_while_away_expires_from_request_time(cli, github):
    monitor = pulls.PullMonitor(cli.project)
    monitor.view(linked(), None, NOW, refresh=False)
    late = monitor.view(linked(), None, NOW + timedelta(minutes=6), refresh=False)
    assert not late.pull and github == [("org/app", 42)] * 2


def test_change_of_origin_never_reuses_another_repositorys_checks(cli, github):
    monitor = pulls.PullMonitor(cli.project)
    monitor.view(linked(), None, NOW, refresh=False)
    assert monitor.view(linked(), None, NOW, refresh=False).repository == "org/app"
    git(["remote", "set-url", "origin", "https://github.com/org/other.git"], cli.project)
    monitor.view(linked(), 7, NOW, refresh=True)
    assert not monitor.view(linked(), None, NOW, refresh=False).pull
    assert monitor.view(linked(), None, NOW, refresh=False).repository == "org/other"
    assert github == [("org/app", 42), ("org/other", 7), ("org/other", 42)]


@pytest.mark.parametrize("worktree", [False, True])
def test_origin_change_invalidates_same_number_without_manual_refresh(cli, github, worktree):
    project = cli.project
    if worktree:
        project = cli.project.parent / "linked"
        git(["-c", "user.name=Test", "-c", "user.email=test@example.com",
             "commit", "--allow-empty", "-m", "initial"], cli.project)
        git(["worktree", "add", "--detach", str(project)], cli.project)
    monitor = pulls.PullMonitor(project)
    monitor.view(linked(), None, NOW, refresh=False)
    assert monitor.view(linked(), None, NOW, refresh=False).repository == "org/app"
    git(["remote", "set-url", "origin", "https://github.com/org/other.git"], cli.project)
    assert not monitor.view(linked(), None, NOW, refresh=False).pull
    assert monitor.view(linked(), None, NOW, refresh=False).repository == "org/other"
    assert github == [("org/app", 42), ("org/other", 42)]


def test_origin_change_while_fetching_discards_the_old_response(cli, github, monkeypatch):
    def fetch(repository, number):
        github.append((repository, number))
        if repository == "org/app":
            git(["remote", "set-url", "origin", "https://github.com/org/other.git"], cli.project)
        return PR

    monkeypatch.setattr(pulls, "fetch_pull_request", fetch)
    monitor = pulls.PullMonitor(cli.project)
    monitor.view(linked(), None, NOW, refresh=False)
    assert not monitor.view(linked(), None, NOW, refresh=False).pull
    assert monitor.view(linked(), None, NOW, refresh=False).repository == "org/other"
    assert github == [("org/app", 42), ("org/other", 42)]


def test_missing_git_config_hides_cached_success_without_contacting_github(cli, github):
    monitor = pulls.PullMonitor(cli.project)
    monitor.view(linked(), None, NOW, refresh=False)
    assert monitor.view(linked(), None, NOW, refresh=False).pull == PR
    config = cli.project / ".git" / "config"
    config.rename(config.with_suffix(".saved"))
    assert not monitor.view(linked(), None, NOW, refresh=False).pull
    unavailable = monitor.view(linked(), None, NOW, refresh=False)
    assert not unavailable.pull and "origin" in unavailable.message
    assert github == [("org/app", 42)]


def test_refresh_during_slow_request_discards_superseded_result(cli, monkeypatch, github):
    queued = []
    monkeypatch.setattr(pulls.Thread, "start", lambda thread: queued.append(thread.run))
    monitor = pulls.PullMonitor(cli.project)
    for refresh in (False, True, True):
        assert not monitor.view(linked(), None, NOW, refresh=refresh).pull
    assert len(queued) == 1
    queued.pop()()
    assert not monitor.view(linked(), None, NOW, refresh=False).pull
    queued.pop()()
    assert monitor.view(linked(), None, NOW, refresh=False).pull == PR
    assert github == [("org/app", 42)] * 2


@pytest.mark.parametrize("state,label", [
    ("merged", "✓ 已合并"), ("draft", "草稿"), ("closed", "已关闭"),
])
def test_pr_state_and_approvals_do_not_confirm_security_or_local_report(
    cli, monkeypatch, github, state, label,
):
    approved = replace(PR, state=state, checks=(), review="approved")
    monkeypatch.setattr(pulls, "fetch_pull_request", lambda *_: approved)
    panel = status_frames(cli, monkeypatch, payload(linked()), "p")[-1]
    assert label in panel and "CI 无记录" in panel and "已有批准" in panel
    assert "需人工审查" in panel and "等待确认" in panel
    assert ("尚未合并" in panel) == (state != "merged")


def test_session_override_can_be_cleared_without_changing_report(cli, monkeypatch, github):
    frames = status_frames(cli, monkeypatch, payload(linked()), ":pr 17\n :pr auto\n ")
    assert any("GitHub PR #17" in frame for frame in frames)
    assert "GitHub PR #42" in frames[-1] and "CI 2/2" in frames[-1]
    assert github == [("org/app", 42), ("org/app", 17)]


@pytest.mark.parametrize("builder,reviewer,verdict,expected", [
    ({"model": "one"}, {"model": "two"}, {"model": "two"}, 0),
    ({"agent": "Ada"}, {"agent": "ada", "model": "two"}, {"model": "two"}, 0),
    ({"agent": "Ada"}, {"agent": "Lin"}, {}, 1),
    ({"agent": "Ada"}, {}, {"agent": "Lin"}, 1),
    ({"agent": "Ada"}, {"agent": "Lin"}, {"agent": "Ada"}, 0),
    ({"agent": "Ada"}, {"agent": "token=hidden-value"}, {}, 0),
])
def test_pr_progress_uses_agents_from_the_latest_attempt(
    cli, monkeypatch, builder, reviewer, verdict, expected,
):
    workspace_path = build_workspace(cli.project)
    events = [
        {"type": "ticket_start", "agent": "Old"},
        {"type": "verification_start", "agent": "Other"},
        {"type": "verification_retry"},
        {"type": "ticket_start", **builder},
        {"type": "verification_start", **reviewer},
        {"type": "verification_pass", **verdict},
    ]
    implementation = {
        "schema": 1, "status": "in-progress",
        "tickets": {"T001": {"status": "verified", "attempts": 1,
                             "implemented_by": builder.get("agent", "one")}},
        "events": [dict(entry, ticket="T001") for entry in events],
    }
    (workspace_path / "metadata/implementation.json").write_text(json.dumps(implementation))
    data = status.collect(cli.project)
    panel = status_frames(cli, monkeypatch, data, "p")[-1]
    assert f"独立验证 {expected}/1" in panel
    assert "hidden-value" not in json.dumps(data)


@pytest.mark.parametrize("actor", ["已隐藏", "未记录", "a / different", "token=hidden-value", "model-only", ""])
def test_independent_verification_requires_two_distinct_recorded_actors(cli, monkeypatch, github, actor):
    item = linked()
    item["tickets"][0]["verified_by"] = actor
    panel = status_frames(cli, monkeypatch, payload(item), "p")[-1]
    assert "独立验证 0/1" in panel and "hidden-value" not in panel


def test_compact_fallback_restores_workspace_navigation(cli, monkeypatch, github):
    from sek.tui import app

    sizes = iter([(24, 80), (24, 80), (24, 79), (24, 80), (24, 80)])

    data = payload(linked(), linked("web", "PR #13"))
    original = app._loop

    def loop(screen, session):
        screen.getmaxyx = lambda: next(sizes)
        return original(screen, session)

    monkeypatch.setattr(app, "_loop", loop)
    frames = status_frames(cli, monkeypatch, data, "p  j")
    assert "GitHub PR #42" in frames[1]
    assert "PR #13" in frames[-1] and "正在读取 GitHub" in frames[-1]
