from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import Runner, git, write
from test_task_definition_checks import build_workspace

ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT_SCRIPTS = ROOT / "skills" / "implement" / "scripts"
TASK_SCRIPTS = ROOT / "skills" / "task-definition" / "scripts"
for script_dir in (IMPLEMENT_SCRIPTS, TASK_SCRIPTS):
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))

import implementation_state  # noqa: E402
import planning_common  # noqa: E402
import preflight  # noqa: E402
import report  # noqa: E402
import worktree  # noqa: E402
import workflow  # noqa: E402


def _ticket_text(ticket_id: str, blocked_by: str = "None — can start immediately") -> str:
    return (
        f"# {ticket_id} — Example\n\n"
        "**Parent Feature:** F001 Example\n"
        "**Spec:** `specs/F001-login.md`\n"
        "**Type:** feature\n\n"
        "## What to Build\n\n"
        "Example work.\n\n"
        "## Why This Is a Separate Ticket\n\n"
        "Independent slice.\n\n"
        "## Scope\n\n"
        "Example scope.\n\n"
        "## Out of Scope\n\n"
        "Nothing else.\n\n"
        "## Requirements\n\n"
        "- `AC-01`\n\n"
        "## Blocked by\n\n"
        f"- {blocked_by}\n\n"
        "## Implementation Guidance\n\n"
        "Example guidance.\n\n"
        "## Testing Strategy\n\n"
        "Example test.\n\n"
        "## Acceptance Criteria\n\n"
        "- [ ] Example criterion (AC-01)\n\n"
        "## Completion Criteria\n\n"
        "- [ ] Required tests pass.\n"
    )


def test_implement_skill_contract_and_install(
    cli: Runner, remote: Path, capsys
) -> None:
    skill = ROOT / "skills" / "implement" / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    assert "name: implement" in text
    assert "disable-model-invocation: true" in text
    for phrase in (
        "peibin-skills",
        "fresh implementer",
        "independent fresh verifier",
        "fresh final integration",
        "git worktree list",
        "git worktree repair",
        "metadata/implementation.json",
        "approved planning",
        "Do not create a pull request",
        "confirmation",
        "TDD",
        "seams",
        "retry",
        "blocked",
        "passed/failed/not run",
    ):
        assert phrase in text
    assert (ROOT / "skills" / "implement" / "workflow.yaml").is_file()
    for name in (
        "implementation_state.py",
        "preflight.py",
        "workflow.py",
        "worktree.py",
        "report.py",
    ):
        assert (IMPLEMENT_SCRIPTS / name).is_file()

    source = remote.parent / "source"
    for path in (ROOT / "skills" / "implement").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(ROOT).as_posix()
            write(source, relative, path.read_text(encoding="utf-8"))
    git(["add", "."], source)
    git(["commit", "-m", "add implement skill"], source)
    git(["push", str(remote), "main"], source)
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    installed = cli.home / ".agents" / "skills" / "implement" / "SKILL.md"
    assert installed.is_file()
    assert (installed.parent / "scripts" / "preflight.py").is_file()
    capsys.readouterr()
    assert cli.run("skills", "list") == 0
    assert "implement" in capsys.readouterr().out


def test_implementation_state_lifecycle_and_resume(tmp_path: Path) -> None:
    workspace = tmp_path / "planning"
    (workspace / "tickets").mkdir(parents=True)
    (workspace / "tickets" / "T001-a.md").write_text("x", encoding="utf-8")
    (workspace / "tickets" / "T002-b.md").write_text("x", encoding="utf-8")
    brief = workspace / "requirement-brief.md"
    brief.write_text("approved\n", encoding="utf-8")
    before = brief.read_bytes()

    state, created = implementation_state.ensure_state(workspace)
    assert created
    assert state["status"] == "pending"
    assert set(state["tickets"]) == {"T001", "T002"}

    implementation_state.set_ticket_phase(state, "T001", "verified", commit="abc123")
    implementation_state.set_ticket_phase(state, "T002", "failed", note="tests failed")
    state["tickets"]["T002"]["attempts"] = 1
    implementation_state.save_state(workspace, state)

    loaded, problems = implementation_state.load_state(workspace)
    assert problems == []
    assert loaded["status"] == "failed"
    assert loaded["tickets"]["T001"]["status"] == "verified"

    resumed = implementation_state.resume_state(loaded, ["T001", "T002"])
    assert resumed["status"] == "in-progress"
    assert resumed["tickets"]["T001"]["status"] == "verified"
    assert resumed["tickets"]["T002"]["status"] == "pending"
    assert resumed["tickets"]["T002"]["attempts"] == 0
    assert brief.read_bytes() == before


def test_implementation_state_malformed_is_not_overwritten(tmp_path: Path) -> None:
    workspace = tmp_path / "planning"
    workspace.mkdir()
    path = workspace / "metadata" / "implementation.json"
    path.parent.mkdir()
    path.write_text("{bad", encoding="utf-8")
    state, problems = implementation_state.load_state(workspace)
    assert state is None
    assert any("unreadable" in problem for problem in problems)
    assert path.read_text(encoding="utf-8") == "{bad"


def test_preflight_accepts_approved_workspace_and_refuses_invalid(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    result = preflight.preflight(workspace)
    assert result["ok"] is True
    assert result["problems"] == []
    assert result["ready"] == ["T001"]
    assert result["tickets"][0]["id"] == "T001"

    unknown = preflight.preflight(workspace, "T999")
    assert unknown["ok"] is False
    assert any("unknown ticket" in problem for problem in unknown["problems"])

    stale = preflight.preflight(workspace, "T001")
    assert stale["ok"] is True
    (workspace / "requirement-brief.md").write_text(
        (workspace / "requirement-brief.md").read_text(encoding="utf-8") + "\n",
        encoding="utf-8",
    )
    broken = preflight.preflight(workspace)
    assert broken["ok"] is False
    assert broken["problems"]


def test_preflight_blocks_ticket_dependencies_and_unlocked_resume(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace, "tickets/T002-next.md", _ticket_text("T002", "T001"))
    (workspace / "tickets" / "T002-next.md").write_text(
        _ticket_text("T002", "T001"), encoding="utf-8"
    )

    class FakeCheck:
        @staticmethod
        def check(path: Path) -> list[str]:
            return []

    monkeypatch.setattr(
        preflight,
        "_load_planning_modules",
        lambda scripts: (FakeCheck, planning_common),
    )
    result = preflight.preflight(workspace)
    assert result["ok"] is True
    assert result["ready"] == ["T001"]

    blocked = preflight.preflight(workspace, "T002")
    assert blocked["ok"] is False
    assert any("blocked by" in problem for problem in blocked["problems"])

    state = implementation_state.new_state(["T001", "T002"])
    implementation_state.set_ticket_phase(state, "T001", "verified")
    implementation_state.save_state(workspace, state)
    result = preflight.preflight(workspace)
    assert result["ready"] == ["T002"]
    assert result["verified"] == ["T001"]
    selected = preflight.preflight(workspace, "T002")
    assert selected["ok"] is True and selected["ready"] == ["T002"]
    already = preflight.preflight(workspace, "T001")
    assert already["ok"] is True and already["already_verified"] is True


def test_preflight_reports_unresolved_open_question(tmp_path: Path) -> None:
    spec = tmp_path / "specs" / "F001-login.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(
        "# Feature Spec F001: Login\n\n## Open Questions\n\n- Which login provider?\n",
        encoding="utf-8",
    )
    problems = preflight.unresolved_open_questions(tmp_path, planning_common)
    assert any("unresolved open question" in problem for problem in problems)


def test_ready_ticket_order_and_retry_stop_transitions() -> None:
    tickets = [
        {"id": "T003", "blocked_by": ["T002"]},
        {"id": "T001", "blocked_by": []},
        {"id": "T002", "blocked_by": ["T001"]},
    ]
    phases = {"T001": "pending", "T002": "pending", "T003": "pending"}
    assert workflow.ready_tickets(tickets, phases) == ["T001"]
    phases["T001"] = "verified"
    assert workflow.ready_tickets(tickets, phases) == ["T002"]
    phases["T002"] = "verified"
    assert workflow.ready_tickets(tickets, phases) == ["T003"]

    state = implementation_state.new_state(["T001"])
    workflow.mark_ticket_in_progress(state, "T001")
    assert workflow.apply_ticket_verification(state, "T001", False) == "retry"
    assert state["tickets"]["T001"]["status"] == "pending"
    assert state["tickets"]["T001"]["attempts"] == 1
    assert workflow.apply_ticket_verification(state, "T001", False) == "failed"
    assert state["tickets"]["T001"]["status"] == "failed"
    assert state["status"] == "failed"

    state2 = implementation_state.new_state(["T001"])
    assert workflow.apply_ticket_verification(state2, "T001", True, commit="abc") == "verified"
    assert state2["tickets"]["T001"]["status"] == "verified"
    assert state2["tickets"]["T001"]["commit"] == "abc"
    assert workflow.apply_final_verification(state2, True) == "awaiting-confirmation"
    assert state2["status"] == "in-progress"
    assert state2["awaiting_confirmation"] is True
    workflow.confirm_report(state2)
    assert state2["status"] == "completed"

    blocked = implementation_state.new_state(["T001"])
    workflow.mark_ticket_blocked(blocked, "T001", note="spec conflict")
    assert blocked["status"] == "blocked" and blocked["tickets"]["T001"]["status"] == "blocked"

    failed = implementation_state.new_state(["T001"])
    assert workflow.apply_final_verification(failed, False) == "failed"
    assert failed["status"] == "failed"


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    git(["init", "-b", "main"], path)
    git(["config", "user.email", "test@example.com"], path)
    git(["config", "user.name", "Test"], path)
    (path / "README.md").write_text("base\n", encoding="utf-8")
    git(["add", "."], path)
    git(["commit", "-m", "initial"], path)
    return path


def test_worktree_prepare_reuse_unsafe_and_commit(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    target = worktree.prepare_worktree(repo, "T001-login")
    assert target == repo / ".worktrees" / "t001-login"
    assert target.is_dir()
    assert worktree.prepare_worktree(repo, "T001-login") == target
    entries = worktree.worktree_entries(repo)
    assert any(Path(entry["worktree"]) == target for entry in entries)
    assert any(entry["branch"] == "refs/heads/feat/t001-login" for entry in entries)

    (target / "changed.txt").write_text("work\n", encoding="utf-8")
    commit = worktree.commit_verified_ticket(target, "T001", "Password login")
    assert len(commit) == 40
    message = subprocess.run(
        ["git", "log", "-1", "--pretty=%s"], cwd=target, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert message == "feat(t001): password login"
    with pytest.raises(worktree.WorktreeError):
        worktree.commit_verified_ticket(target, "T001", "Password login")

    unregistered = repo / ".worktrees" / "other"
    unregistered.mkdir()
    with pytest.raises(worktree.WorktreeError):
        worktree.prepare_worktree(repo, "other")


def test_worktree_parse_and_repair_prunable(tmp_path: Path, monkeypatch) -> None:
    output = (
        "worktree /repo\nHEAD abc\nbranch refs/heads/main\n\n"
        "worktree /old\nHEAD def\nprunable gitdir file points to non-existent location\n"
    )
    entries = worktree.parse_worktree_list(output)
    assert entries[1]["prunable"] is True
    calls: list[list[str]] = []

    def fake_run(args: list[str], cwd: Path) -> str:
        calls.append(args)
        if args[:2] == ["worktree", "list"]:
            if any(call[:2] == ["worktree", "repair"] for call in calls):
                return "worktree /repo\nHEAD abc\nbranch refs/heads/main\n"
            return output
        if args[:2] == ["worktree", "repair"]:
            return ""
        raise AssertionError(args)

    monkeypatch.setattr(worktree, "_run", fake_run)
    repaired = worktree.repair_prunable(tmp_path)
    assert [entry["worktree"] for entry in repaired] == ["/repo"]
    assert ["worktree", "repair"] in calls


def test_report_render_write_and_confirmation(tmp_path: Path) -> None:
    state = implementation_state.new_state(["T001", "T002"])
    implementation_state.set_ticket_phase(state, "T001", "verified", commit="abc123")
    implementation_state.set_ticket_phase(state, "T002", "verified", commit="def456")
    workflow.apply_final_verification(state, True)
    text = report.render_report(
        "login",
        state,
        commits=["abc123 feat(t001): login"],
        changed_files=["app/login.py", "tests/test_login.py"],
        verification={
            "passed": ["pytest tests/test_login.py"],
            "failed": [],
            "not_run": ["browser smoke"],
        },
        blockers=[],
        limitations=["No browser test environment"],
    )
    for expected in (
        "# Implementation Report",
        "Overall status: `in-progress`",
        "Confirmation: required",
        "| T001 | verified | abc123 |",
        "abc123 feat(t001): login",
        "app/login.py",
        "### Passed",
        "pytest tests/test_login.py",
        "### Not Run",
        "browser smoke",
        "No browser test environment",
        "Confirm this report",
    ):
        assert expected in text
    path = report.write_report(tmp_path / "workspace", text)
    assert path == tmp_path / "workspace" / "reports" / "implementation-report.md"
    assert path.read_text(encoding="utf-8") == text
    assert state["awaiting_confirmation"] is True
    assert state["status"] == "in-progress"
    workflow.confirm_report(state)
    assert state["status"] == "completed"
