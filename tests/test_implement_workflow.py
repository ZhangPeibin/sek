from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import Runner, git, write
from test_plan_it_checks import build_workspace

ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT_SCRIPTS = ROOT / "skills" / "make-it" / "scripts"
TASK_SCRIPTS = ROOT / "skills" / "plan-it" / "scripts"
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
    skill = ROOT / "skills" / "make-it" / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    assert "name: make-it" in text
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
    assert (ROOT / "skills" / "make-it" / "workflow.yaml").is_file()
    for name in (
        "implementation_state.py",
        "preflight.py",
        "workflow.py",
        "worktree.py",
        "report.py",
    ):
        assert (IMPLEMENT_SCRIPTS / name).is_file()

    source = remote.parent / "source"
    for path in (ROOT / "skills" / "make-it").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(ROOT).as_posix()
            write(source, relative, path.read_text(encoding="utf-8"))
    git(["add", "."], source)
    git(["commit", "-m", "add make-it skill"], source)
    git(["push", str(remote), "main"], source)
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    installed = cli.home / ".agents" / "skills" / "make-it" / "SKILL.md"
    assert installed.is_file()
    assert (installed.parent / "scripts" / "preflight.py").is_file()
    capsys.readouterr()
    assert cli.run("skills", "list") == 0
    assert "make-it" in capsys.readouterr().out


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
    assert workflow.ready_tickets(
        [{"id": "T001"}, {"id": "T002", "blocked_by": ["T001"]}],
        workflow.phases_from_state(resumed),
    ) == ["T002"]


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
    write(workspace, "tickets/T003-parallel.md", _ticket_text("T003"))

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
    assert result["ready"] == ["T001", "T003"]

    blocked = preflight.preflight(workspace, "T002")
    assert blocked["ok"] is False
    assert any("blocked by" in problem for problem in blocked["problems"])

    state = implementation_state.new_state(["T001", "T002", "T003"])
    implementation_state.set_ticket_phase(state, "T001", "verified")
    implementation_state.save_state(workspace, state)
    result = preflight.preflight(workspace)
    assert result["ready"] == ["T002", "T003"]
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


def test_ready_ticket_order_and_retry_stop_transitions(tmp_path) -> None:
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
    _present(tmp_path, state2)
    assert state2["status"] == "in-progress"
    assert state2["awaiting_confirmation"] is True
    workflow.confirm_report(state2, tmp_path)
    assert state2["status"] == "completed"

    blocked = implementation_state.new_state(["T001"])
    workflow.mark_ticket_blocked(blocked, "T001", note="spec conflict")
    assert blocked["status"] == "blocked" and blocked["tickets"]["T001"]["status"] == "blocked"

    failed = _verified_state()
    assert _integrate(tmp_path, failed, review="regression") == "failed"
    assert failed["status"] == "failed"


def _clock(monkeypatch, *timestamps: str):
    values = iter(timestamps)
    monkeypatch.setattr(implementation_state, "_now", lambda: next(values))


def _assert_utc_timestamp(value: object) -> None:
    assert isinstance(value, str) and value.endswith("Z")
    implementation_state.datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_implementation_state_init_has_no_fabricated_timing_or_events() -> None:
    state = implementation_state.new_state(["T001", "T002"])
    assert state["schema"] == 1
    assert state["status"] == "pending"
    assert "started_at" not in state
    assert state["events"] == []
    for entry in state["tickets"].values():
        assert entry == {"status": "pending", "attempts": 0}


def test_implementation_state_in_progress_records_workspace_and_ticket_starts(
    monkeypatch,
) -> None:
    state = implementation_state.new_state(["T001", "T002"])
    _clock(
        monkeypatch,
        "2026-12-22T10:00:00Z",
        "2026-12-22T10:05:00Z",
    )
    implementation_state.set_ticket_phase(state, "T001", "in-progress")
    assert state["status"] == "in-progress"
    assert state["started_at"] == "2026-12-22T10:00:00Z"
    assert state["tickets"]["T001"]["started_at"] == "2026-12-22T10:00:00Z"
    assert state["tickets"]["T001"]["updated_at"] == "2026-12-22T10:00:00Z"
    assert state["events"] == [
        {"type": "workspace_start", "timestamp": "2026-12-22T10:00:00Z"},
        {
            "type": "ticket_start",
            "timestamp": "2026-12-22T10:00:00Z",
            "ticket": "T001",
            "attempt": 0,
        },
    ]

    implementation_state.set_ticket_phase(state, "T002", "in-progress")
    assert state["started_at"] == "2026-12-22T10:00:00Z"
    assert state["tickets"]["T002"]["started_at"] == "2026-12-22T10:05:00Z"
    assert [event["type"] for event in state["events"]] == [
        "workspace_start",
        "ticket_start",
        "ticket_start",
    ]


def test_workflow_verification_records_retry_failure_and_repeated_attempts(
    monkeypatch,
) -> None:
    state = implementation_state.new_state(["T001"])
    _clock(
        monkeypatch,
        "2026-12-22T10:00:00Z",
        "2026-12-22T10:01:00Z",
        "2026-12-22T10:02:00Z",
        "2026-12-22T10:03:00Z",
        "2026-12-22T10:04:00Z",
        "2026-12-22T10:05:00Z",
    )
    workflow.mark_ticket_in_progress(state, "T001")
    workflow.mark_ticket_verifying(state, "T001")
    assert state["tickets"]["T001"]["status"] == "verifying"
    assert (
        state["tickets"]["T001"]["verification_started_at"]
        == "2026-12-22T10:01:00Z"
    )
    assert state["status"] == "in-progress"
    assert state["events"][-1] == {
        "type": "verification_start",
        "timestamp": "2026-12-22T10:01:00Z",
        "ticket": "T001",
        "attempt": 0,
    }

    assert (
        workflow.apply_ticket_verification(
            state, "T001", False, note="first failure"
        )
        == "retry"
    )
    entry = state["tickets"]["T001"]
    assert entry["status"] == "pending"
    assert entry["attempts"] == 1
    assert entry["note"] == "first failure"
    assert entry["updated_at"] == "2026-12-22T10:02:00Z"
    for field in ("started_at", "verification_started_at", "finished_at"):
        assert field not in entry
    assert state["status"] == "in-progress"
    assert state["events"][-1] == {
        "type": "verification_retry",
        "timestamp": "2026-12-22T10:02:00Z",
        "ticket": "T001",
        "attempt": 1,
        "note": "first failure",
    }

    workflow.mark_ticket_in_progress(state, "T001")
    assert entry["started_at"] == "2026-12-22T10:03:00Z"
    workflow.mark_ticket_verifying(state, "T001")
    assert (
        entry["verification_started_at"] == "2026-12-22T10:04:00Z"
    )
    assert (
        workflow.apply_ticket_verification(
            state, "T001", False, note="second failure"
        )
        == "failed"
    )
    assert entry["status"] == "failed"
    assert entry["attempts"] == 1
    assert entry["started_at"] == "2026-12-22T10:03:00Z"
    assert entry["finished_at"] == "2026-12-22T10:05:00Z"
    assert entry["updated_at"] == "2026-12-22T10:05:00Z"
    assert "verification_started_at" not in entry
    assert state["status"] == "failed"
    assert [event["type"] for event in state["events"]] == [
        "workspace_start",
        "ticket_start",
        "verification_start",
        "verification_retry",
        "ticket_start",
        "verification_start",
        "verification_failure",
    ]
    assert state["events"][-1] == {
        "type": "verification_failure",
        "timestamp": "2026-12-22T10:05:00Z",
        "ticket": "T001",
        "attempt": 1,
        "note": "second failure",
    }
    assert [event["timestamp"] for event in state["events"]] == [
        "2026-12-22T10:00:00Z",
        "2026-12-22T10:00:00Z",
        "2026-12-22T10:01:00Z",
        "2026-12-22T10:02:00Z",
        "2026-12-22T10:03:00Z",
        "2026-12-22T10:04:00Z",
        "2026-12-22T10:05:00Z",
    ]
    assert state["events"][4]["attempt"] == 1


def test_workflow_verification_pass_records_finish_commit_and_note(
    monkeypatch,
) -> None:
    state = implementation_state.new_state(["T001"])
    _clock(
        monkeypatch,
        "2026-12-22T11:00:00Z",
        "2026-12-22T11:01:00Z",
        "2026-12-22T11:02:00Z",
    )
    workflow.mark_ticket_in_progress(state, "T001")
    workflow.mark_ticket_verifying(state, "T001")
    assert (
        workflow.apply_ticket_verification(
            state, "T001", True, commit="abc123", note="verified locally"
        )
        == "verified"
    )
    entry = state["tickets"]["T001"]
    assert entry["status"] == "verified"
    assert entry["started_at"] == "2026-12-22T11:00:00Z"
    assert entry["finished_at"] == "2026-12-22T11:02:00Z"
    assert entry["updated_at"] == "2026-12-22T11:02:00Z"
    assert "verification_started_at" not in entry
    assert entry["commit"] == "abc123"
    assert entry["note"] == "verified locally"
    assert state["events"][-1] == {
        "type": "verification_pass",
        "timestamp": "2026-12-22T11:02:00Z",
        "ticket": "T001",
        "attempt": 0,
        "commit": "abc123",
        "note": "verified locally",
    }


def test_ticket_block_and_pending_reset_clear_timing_and_append_events(
    monkeypatch,
) -> None:
    pending = implementation_state.new_state(["T001"])
    state = implementation_state.new_state(["T001"])
    _clock(monkeypatch, "2026-12-22T12:00:00Z")
    workflow.mark_ticket_blocked(pending, "T001", note="spec conflict")
    assert pending["status"] == "blocked"
    entry = pending["tickets"]["T001"]
    assert entry["status"] == "blocked"
    assert entry["updated_at"] == "2026-12-22T12:00:00Z"
    for field in ("started_at", "verification_started_at", "finished_at"):
        assert field not in entry
    assert "started_at" not in pending
    assert pending["events"] == [
        {
            "type": "ticket_block",
            "timestamp": "2026-12-22T12:00:00Z",
            "ticket": "T001",
            "note": "spec conflict",
        }
    ]

    _clock(
        monkeypatch,
        "2026-12-22T12:10:00Z",
        "2026-12-22T12:11:00Z",
        "2026-12-22T12:12:00Z",
        "2026-12-22T12:13:00Z",
        "2026-12-22T12:14:00Z",
        "2026-12-22T12:15:00Z",
    )
    workflow.mark_ticket_in_progress(state, "T001")
    workflow.mark_ticket_verifying(state, "T001")
    workflow.apply_ticket_verification(state, "T001", False)
    workflow.mark_ticket_in_progress(state, "T001")
    workflow.mark_ticket_verifying(state, "T001")
    workflow.apply_ticket_verification(state, "T001", False)
    monkeypatch.setattr(
        implementation_state, "_now", lambda: "2026-12-22T12:16:00Z"
    )
    implementation_state.set_ticket_phase(
        state, "T001", "pending", note="manual reset"
    )
    entry = state["tickets"]["T001"]
    assert entry["status"] == "pending"
    assert entry["attempts"] == 0
    assert entry["updated_at"] == "2026-12-22T12:16:00Z"
    for field in ("started_at", "verification_started_at", "finished_at"):
        assert field not in entry
    assert state["status"] == "in-progress"
    assert state["events"][-1] == {
        "type": "ticket_pending_reset",
        "timestamp": "2026-12-22T12:16:00Z",
        "ticket": "T001",
        "note": "manual reset",
    }
    assert [event["type"] for event in state["events"]][:6] == [
        "workspace_start",
        "ticket_start",
        "verification_start",
        "verification_retry",
        "ticket_start",
        "verification_start",
    ]


def _verified_state() -> dict:
    return {
        "schema": 1,
        "status": "in-progress",
        "tickets": {"T001": {"status": "verified", "attempts": 0, "commit": "abc"}},
        "events": [],
    }


@pytest.mark.parametrize("command", ["resume", "confirm"])
def test_failed_integration_never_completes_from_state_cli(
    tmp_path: Path, command: str, capsys
) -> None:
    workspace = build_workspace(tmp_path)
    approved = {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    state = implementation_state.new_state(["T001"])
    workflow.apply_ticket_verification(state, "T001", True, commit="abc123")
    _integrate(workspace, state, review="regression")
    before = implementation_state.save_state(workspace, state)
    path = implementation_state.state_path(workspace)
    original = path.read_bytes()

    result = implementation_state.main([str(workspace), command])
    if command == "confirm":
        assert result == 1
        assert "not awaiting confirmation" in capsys.readouterr().err
        assert path.read_bytes() == original
    else:
        assert result == 0
        resumed = json.loads(path.read_text())
        assert resumed["status"] == "failed"
        assert resumed["awaiting_confirmation"] is False
        assert resumed["tickets"] == before["tickets"]
        assert resumed["started_at"] == before["started_at"]
        assert resumed["events"][:-1] == before["events"]
        assert resumed["events"][-1]["type"] == "workspace_resume"
    assert {p: p.read_bytes() for p in approved} == approved


@pytest.mark.parametrize("status", ["in-progress", "completed"])
def test_verified_legacy_resume_requires_integration_evidence(status: str) -> None:
    state = _verified_state()
    state["status"] = status
    del state["events"]
    resumed = implementation_state.resume_state(state)
    assert resumed["status"] == "in-progress"
    assert resumed["tickets"] == state["tickets"]
    assert "started_at" not in resumed
    assert [event["type"] for event in resumed["events"]] == ["workspace_resume"]
    with pytest.raises(implementation_state.StateError, match="not awaiting confirmation"):
        implementation_state.confirm_report(resumed)


@pytest.mark.parametrize("confirm", [workflow.confirm_report, implementation_state.confirm_report])
@pytest.mark.parametrize("invalid", ["failed", "unfinished", "empty", "false-flag"])
def test_confirmation_rejects_invalid_awaiting_state(confirm, invalid: str) -> None:
    state = _verified_state()
    state["awaiting_confirmation"] = True
    if invalid == "failed":
        state["status"] = "failed"
    elif invalid == "unfinished":
        state["tickets"]["T001"]["status"] = "pending"
    elif invalid == "empty":
        state["tickets"] = {}
    else:
        state["awaiting_confirmation"] = "false"
    before = workflow.clone_state(state)
    with pytest.raises(implementation_state.StateError, match="not awaiting confirmation"):
        confirm(state)
    assert state == before


def test_ticket_changes_invalidate_pending_confirmation(tmp_path) -> None:
    state = _verified_state()
    _present(tmp_path, state)
    workflow.apply_ticket_verification(state, "T001", True, commit="def")
    with pytest.raises(implementation_state.StateError, match="not awaiting confirmation"):
        workflow.confirm_report(state)


def test_resume_preserves_awaiting_and_confirmed_evidence(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    state = _verified_state()
    _present(workspace, state)
    resumed = implementation_state.resume_state(state)
    assert resumed["status"] == "in-progress"
    assert resumed["awaiting_confirmation"] is True
    implementation_state.save_state(workspace, resumed)
    assert implementation_state.main([str(workspace), "confirm"]) == 0
    confirmed, problems = implementation_state.load_state(workspace)
    assert not problems
    assert confirmed["status"] == "completed"
    assert confirmed["events"][-1]["type"] == "report_confirmed"
    assert implementation_state.resume_state(confirmed) == confirmed


def test_confirmation_and_rejection_append_events_and_clear_flag(
    monkeypatch, tmp_path,
) -> None:
    state = _verified_state()
    _integrate(tmp_path, state)
    _clock(
        monkeypatch,
        "2026-12-22T13:00:00Z",
        "2026-12-22T13:01:00Z",
    )
    implementation_state.mark_awaiting_confirmation(state, tmp_path, state["report_sha256"])
    assert state["awaiting_confirmation"] is True
    assert state["status"] == "in-progress"
    assert state["events"] == [
        {"type": "awaiting_confirmation", "timestamp": "2026-12-22T13:00:00Z"}
    ]
    workflow.confirm_report(state, tmp_path)
    assert state["status"] == "completed"
    assert state["awaiting_confirmation"] is False
    assert state["events"][-1] == {
        "type": "report_confirmed",
        "timestamp": "2026-12-22T13:01:00Z",
    }

    rejected = _verified_state()
    monkeypatch.setattr(
        implementation_state, "_now", lambda: "2026-12-22T13:02:00Z"
    )
    _present(tmp_path, rejected)
    workflow.reject_report(rejected)
    assert rejected["awaiting_confirmation"] is False
    assert rejected["status"] == "in-progress"
    assert rejected["events"] == [
        {"type": "awaiting_confirmation", "timestamp": "2026-12-22T13:02:00Z"},
        {"type": "report_rejected", "timestamp": "2026-12-22T13:02:00Z"},
    ]


def test_resume_resets_non_verified_tickets_and_preserves_events(
    monkeypatch,
) -> None:
    existing_events = [
        {"type": "workspace_start", "timestamp": "2026-12-22T08:00:00Z"},
        {
            "type": "ticket_start",
            "timestamp": "2026-12-22T08:00:00Z",
            "ticket": "T001",
            "attempt": 0,
        },
        {
            "type": "verification_pass",
            "timestamp": "2026-12-22T08:30:00Z",
            "ticket": "T001",
            "attempt": 0,
            "commit": "abc",
        },
        {
            "type": "verification_start",
            "timestamp": "2026-12-22T09:00:00Z",
            "ticket": "T003",
            "attempt": 1,
        },
    ]
    state = {
        "schema": 1,
        "status": "failed",
        "started_at": "2026-12-22T08:00:00Z",
        "awaiting_confirmation": True,
        "events": existing_events,
        "tickets": {
            "T001": {
                "status": "verified",
                "attempts": 0,
                "started_at": "2026-12-22T08:00:00Z",
                "finished_at": "2026-12-22T08:30:00Z",
                "updated_at": "2026-12-22T08:30:00Z",
                "commit": "abc",
            },
            "T002": {
                "status": "in-progress",
                "attempts": 1,
                "started_at": "2026-12-22T09:10:00Z",
                "updated_at": "2026-12-22T09:10:00Z",
            },
            "T003": {
                "status": "verifying",
                "attempts": 1,
                "started_at": "2026-12-22T09:00:00Z",
                "verification_started_at": "2026-12-22T09:05:00Z",
                "updated_at": "2026-12-22T09:05:00Z",
            },
            "T004": {
                "status": "failed",
                "attempts": 1,
                "started_at": "2026-12-22T09:20:00Z",
                "finished_at": "2026-12-22T09:30:00Z",
                "updated_at": "2026-12-22T09:30:00Z",
            },
            "T005": {
                "status": "blocked",
                "attempts": 0,
                "updated_at": "2026-12-22T09:40:00Z",
            },
            "T006": {"status": "pending", "attempts": 0},
        },
    }
    before = workflow.clone_state(state)
    monkeypatch.setattr(
        implementation_state, "_now", lambda: "2026-12-22T14:00:00Z"
    )
    resumed = implementation_state.resume_state(state)

    assert state == before
    assert resumed["started_at"] == "2026-12-22T08:00:00Z"
    assert resumed["status"] == "in-progress"
    assert resumed["awaiting_confirmation"] is False
    verified = resumed["tickets"]["T001"]
    assert verified["status"] == "verified"
    assert verified["started_at"] == "2026-12-22T08:00:00Z"
    assert verified["finished_at"] == "2026-12-22T08:30:00Z"
    assert verified["updated_at"] == "2026-12-22T08:30:00Z"
    for ticket_id in ("T002", "T003", "T004", "T005", "T006"):
        entry = resumed["tickets"][ticket_id]
        assert entry["status"] == "pending"
        assert entry["attempts"] == 0
        assert entry["updated_at"] == "2026-12-22T14:00:00Z"
        for field in ("started_at", "verification_started_at", "finished_at"):
            assert field not in entry
    assert resumed["events"][: len(existing_events)] == existing_events
    appended = resumed["events"][len(existing_events) :]
    assert appended == [
        {
            "type": "ticket_pending_reset",
            "timestamp": "2026-12-22T14:00:00Z",
            "ticket": ticket_id,
        }
        for ticket_id in ("T002", "T003", "T004", "T005", "T006")
    ] + [{"type": "workspace_resume", "timestamp": "2026-12-22T14:00:00Z"}]


def test_legacy_state_loads_and_resume_never_fabricates_history(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    workspace = tmp_path / "planning"
    path = workspace / "metadata" / "implementation.json"
    path.parent.mkdir(parents=True)
    legacy = {
        "schema": 1,
        "status": "in-progress",
        "tickets": {
            "T001": {"status": "verified", "attempts": 0, "commit": "abc"},
            "T002": {"status": "failed", "attempts": 1, "note": "old failure"},
        },
        "updated_at": "2026-12-20T09:00:00Z",
    }
    path.write_text(json.dumps(legacy, indent=2), encoding="utf-8")

    loaded, problems = implementation_state.load_state(workspace)
    assert problems == []
    assert loaded is not None
    assert loaded.get("started_at") is None
    assert loaded["events"] == []
    assert "started_at" not in loaded["tickets"]["T001"]
    assert "finished_at" not in loaded["tickets"]["T001"]
    assert "updated_at" not in loaded["tickets"]["T002"]
    assert path.read_text(encoding="utf-8") == json.dumps(legacy, indent=2)

    assert implementation_state.main([str(workspace), "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown.get("started_at") is None
    assert shown["events"] == []

    monkeypatch.setattr(
        implementation_state, "_now", lambda: "2026-12-22T15:00:00Z"
    )
    resumed = implementation_state.resume_state(loaded, ["T001", "T002"])
    assert resumed.get("started_at") is None
    assert resumed["status"] == "in-progress"
    assert resumed["tickets"]["T001"]["status"] == "verified"
    assert "started_at" not in resumed["tickets"]["T001"]
    assert "finished_at" not in resumed["tickets"]["T001"]
    assert resumed["tickets"]["T002"]["status"] == "pending"
    assert resumed["tickets"]["T002"]["attempts"] == 0
    for field in ("started_at", "verification_started_at", "finished_at"):
        assert field not in resumed["tickets"]["T002"]
    assert resumed["tickets"]["T002"]["updated_at"] == "2026-12-22T15:00:00Z"
    assert resumed["events"] == [
        {
            "type": "ticket_pending_reset",
            "timestamp": "2026-12-22T15:00:00Z",
            "ticket": "T002",
        },
        {"type": "workspace_resume", "timestamp": "2026-12-22T15:00:00Z"},
    ]
    assert loaded["events"] == []


def test_legacy_state_edit_records_timing_from_first_new_transition(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "planning"
    path = workspace / "metadata" / "implementation.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "schema": 1,
                "status": "pending",
                "tickets": {"T001": {"status": "pending", "attempts": 0}},
                "updated_at": "2026-12-20T09:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    loaded, problems = implementation_state.load_state(workspace)
    assert problems == []
    monkeypatch.setattr(
        implementation_state, "_now", lambda: "2026-12-22T16:00:00Z"
    )
    implementation_state.set_ticket_phase(loaded, "T001", "in-progress")
    assert loaded["started_at"] == "2026-12-22T16:00:00Z"
    assert loaded["tickets"]["T001"]["started_at"] == "2026-12-22T16:00:00Z"
    assert loaded["tickets"]["T001"]["updated_at"] == "2026-12-22T16:00:00Z"
    assert loaded["events"] == [
        {"type": "workspace_start", "timestamp": "2026-12-22T16:00:00Z"},
        {
            "type": "ticket_start",
            "timestamp": "2026-12-22T16:00:00Z",
            "ticket": "T001",
            "attempt": 0,
        },
    ]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda state: state.update(started_at=123),
        lambda state: state.update(events="bad"),
        lambda state: state["events"].append({"type": "bogus", "timestamp": "2026-12-22T10:00:00Z"}),
        lambda state: state["events"].append({"type": "workspace_start"}),
        lambda state: state["events"].append({"type": "ticket_start", "timestamp": "not-a-date"}),
        lambda state: state["tickets"]["T001"].update(started_at=123),
        lambda state: state["tickets"]["T001"].update(finished_at="nope"),
        lambda state: state["tickets"]["T001"].update(status="bogus"),
    ],
)
def test_validate_state_rejects_malformed_new_fields(mutate) -> None:
    state = implementation_state.new_state(["T001"])
    mutate(state)
    assert implementation_state.validate_state(state)


def test_validate_state_accepts_verifying_phase_and_execution_facts() -> None:
    state = implementation_state.new_state(["T001"])
    state["status"] = "in-progress"
    state["started_at"] = "2026-12-22T10:00:00Z"
    state["tickets"]["T001"] = {
        "status": "verifying",
        "attempts": 1,
        "started_at": "2026-12-22T10:00:00Z",
        "verification_started_at": "2026-12-22T10:05:00Z",
        "updated_at": "2026-12-22T10:05:00Z",
    }
    state["events"] = [
        {"type": "workspace_start", "timestamp": "2026-12-22T10:00:00Z"},
        {
            "type": "verification_start",
            "timestamp": "2026-12-22T10:05:00Z",
            "ticket": "T001",
            "attempt": 1,
        },
    ]
    assert implementation_state.validate_state(state) == []


def test_implementation_state_cli_init_show_and_set_phase_expose_facts(
    tmp_path: Path, capsys
) -> None:
    workspace = tmp_path / "planning"
    (workspace / "tickets").mkdir(parents=True)
    (workspace / "tickets" / "T001-example.md").write_text("x", encoding="utf-8")

    assert implementation_state.main([str(workspace), "init"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "initialized"
    initialized = json.loads("\n".join(out[1:]))
    assert initialized["status"] == "pending"
    assert "started_at" not in initialized
    assert initialized["events"] == []

    assert implementation_state.main([str(workspace), "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["status"] == "pending"
    assert "started_at" not in shown
    assert shown["events"] == []

    assert implementation_state.main(
        [str(workspace), "set-phase", "T001", "in-progress"]
    ) == 0
    started = json.loads(capsys.readouterr().out)
    assert started["status"] == "in-progress"
    _assert_utc_timestamp(started["started_at"])
    ticket = started["tickets"]["T001"]
    assert ticket["status"] == "in-progress"
    _assert_utc_timestamp(ticket["started_at"])
    _assert_utc_timestamp(ticket["updated_at"])
    assert [event["type"] for event in started["events"]] == [
        "workspace_start",
        "ticket_start",
    ]
    assert started["events"][0]["timestamp"] == started["started_at"]
    assert started["events"][1]["ticket"] == "T001"

    assert implementation_state.main(
        [str(workspace), "set-phase", "T001", "verifying"]
    ) == 0
    verifying = json.loads(capsys.readouterr().out)
    assert verifying["status"] == "in-progress"
    assert verifying["started_at"] == started["started_at"]
    ticket = verifying["tickets"]["T001"]
    assert ticket["status"] == "verifying"
    assert ticket["started_at"] == started["tickets"]["T001"]["started_at"]
    _assert_utc_timestamp(ticket["verification_started_at"])
    _assert_utc_timestamp(ticket["updated_at"])
    assert [event["type"] for event in verifying["events"]] == [
        "workspace_start",
        "ticket_start",
        "verification_start",
    ]
    assert (
        verifying["events"][-1]["timestamp"]
        == ticket["verification_started_at"]
    )

    assert implementation_state.main([str(workspace), "show"]) == 0
    persisted = json.loads(capsys.readouterr().out)
    assert persisted == verifying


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
    _present(tmp_path, state)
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
    workflow.confirm_report(state, tmp_path)
    assert state["status"] == "completed"


def test_implementation_state_records_implementer_and_verifier_agents(
    tmp_path: Path, capsys
) -> None:
    workspace = tmp_path / "planning"
    (workspace / "tickets").mkdir(parents=True)
    (workspace / "tickets" / "T001-a.md").write_text("x", encoding="utf-8")
    assert implementation_state.main([str(workspace), "init"]) == 0
    capsys.readouterr()

    assert implementation_state.main(
        [
            str(workspace),
            "set-phase",
            "T001",
            "in-progress",
            "--agent",
            "build",
            "--model",
            "model-a",
        ]
    ) == 0
    started = json.loads(capsys.readouterr().out)
    assert started["tickets"]["T001"]["implemented_by"] == "build / model-a"
    assert started["events"][-1]["agent"] == "build"
    assert started["events"][-1]["model"] == "model-a"

    assert implementation_state.main(
        [
            str(workspace),
            "set-phase",
            "T001",
            "verifying",
            "--agent",
            "verify",
            "--model",
            "model-b",
        ]
    ) == 0
    verifying = json.loads(capsys.readouterr().out)
    assert verifying["tickets"]["T001"]["verified_by"] == "verify / model-b"
    assert verifying["events"][-1]["agent"] == "verify"
    assert verifying["events"][-1]["model"] == "model-b"

    state, problems = implementation_state.load_state(workspace)
    assert problems == []
    assert state is not None
    workflow.mark_ticket_in_progress(
        state, "T001", agent="build-2", model="model-c"
    )
    assert state["tickets"]["T001"]["implemented_by"] == "build-2 / model-c"
    workflow.mark_ticket_verifying(
        state, "T001", agent="verify-2", model="model-d"
    )
    assert state["tickets"]["T001"]["verified_by"] == "verify-2 / model-d"
    workflow.apply_ticket_verification(
        state, "T001", True, commit="abc123", agent="verify-2", model="model-d"
    )
    assert state["tickets"]["T001"]["status"] == "verified"
    assert state["tickets"]["T001"]["verified_by"] == "verify-2 / model-d"
    assert implementation_state.validate_state(state) == []

    state["tickets"]["T001"]["implemented_by"] = 42
    problems = implementation_state.validate_state(state)
    assert any("implemented_by" in problem for problem in problems)


def _integrate(workspace, state, **overrides):
    evidence = {
        "required_checks": ["pytest"],
        "verification": {"passed": ["pytest"], "failed": [], "not_run": []},
        "review": "passed",
        "changed_files": ["app/login.py"],
        "limitations": ["local only"],
    }
    return workflow.apply_final_verification(state, workspace=workspace, **(evidence | overrides))


def _present(workspace, state):
    assert _integrate(workspace, state) == "present-report"
    implementation_state.mark_awaiting_confirmation(
        state, workspace, state["report_sha256"]
    )


@pytest.mark.parametrize("failure", ["failed", "missing", "skipped", "review", "partial"])
def test_retry_replaces_success_with_failed_report(tmp_path, failure):
    workspace = build_workspace(tmp_path)
    state = _verified_state()
    state["status"] = "failed"
    path = report.write_report(workspace, "previous success")
    evidence = {
        "failed": {"verification": {"failed": ["pytest: failed at test_login"]}},
        "missing": {"verification": {}},
        "skipped": {"verification": {"passed": ["lint"], "not_run": ["pytest: skipped"]}},
        "review": {"review": None},
        "partial": {"verification": {"passed": ["lint"]}},
    }[failure]
    assert _integrate(workspace, state, **evidence) == "failed"
    text = path.read_text()
    assert "previous success" not in text
    assert "Confirm this report" not in text
    for field in ("Overall status: `failed`", "| T001 | verified | abc |",
                  "## Commits", "- abc", "app/login.py", "### Passed", "### Failed",
                  "### Not Run", "aggregate diff review", "## Blockers and Conflicts",
                  "local only"):
        assert field in text
    assert implementation_state.main([str(workspace), "confirm"]) == 1
    assert implementation_state.main([str(workspace), "presented", "old"]) == 1


@pytest.mark.parametrize("problem", ["unshown", "removed", "stale", "legacy", "write", "linked-directory"])
def test_unavailable_report_cannot_be_confirmed(tmp_path, problem):
    workspace = build_workspace(tmp_path)
    path = workspace / report.REPORT_PATH
    state = _verified_state()
    state["status"] = "failed"
    if problem == "write":
        path.mkdir()
        with pytest.raises(OSError):
            _integrate(workspace, state)
    elif problem == "legacy":
        state.update(status="in-progress", awaiting_confirmation=True)
        implementation_state.save_state(workspace, state)
    elif problem == "unshown":
        assert _integrate(workspace, state) == "present-report"
        assert path.is_file() and not state["awaiting_confirmation"]
        assert implementation_state.main([str(workspace), "presented", "old"]) == 1
    else:
        _present(workspace, state)
        implementation_state.save_state(workspace, state)
        if problem == "linked-directory":
            target = workspace / "elsewhere"
            path.parent.rename(target)
            path.parent.symlink_to(target, target_is_directory=True)
        elif problem == "removed":
            path.unlink()
        else:
            path.write_text("previous success")
    assert implementation_state.main([str(workspace), "confirm"]) == 1
    assert implementation_state.main([str(workspace), "resume"]) == 0
    resumed, problems = implementation_state.load_state(workspace)
    assert not problems and resumed["status"] != "completed"
    assert not resumed["awaiting_confirmation"]
    assert implementation_state.main([str(workspace), "confirm"]) == 1


@pytest.mark.parametrize("link", ["file", "directory", "hard"])
def test_report_save_preserves_linked_approved_files(tmp_path, link):
    workspace = build_workspace(tmp_path)
    path = workspace / report.REPORT_PATH
    approved = workspace / "code-plan.md"
    original = approved.read_bytes()
    state = _verified_state()
    state["status"] = "failed"
    if link == "hard":
        path.hardlink_to(approved)
        _present(workspace, state)
        assert not path.samefile(approved)
    else:
        if link == "directory":
            target = workspace / "approved"
            path.parent.rename(target)
            path.parent.symlink_to(target, target_is_directory=True)
        else:
            path.symlink_to(approved)
        with pytest.raises(OSError, match="symlink"):
            _integrate(workspace, state)
        if link == "directory":
            assert not (target / path.name).exists()
        saved, problems = implementation_state.load_state(workspace)
        assert not problems and saved["status"] == "failed"
        assert not saved["awaiting_confirmation"] and "report_sha256" not in saved
        assert implementation_state.main([str(workspace), "confirm"]) == 1
    assert approved.read_bytes() == original


@pytest.mark.parametrize("field", ["integration_actor", "next_step", "review", "verification"])
@pytest.mark.parametrize("value", [
    "token=private-value", "run checks --password private-value",
    "run checks --access-token private-value", "run checks --API_KEY 'private-value'",
])
def test_integration_rejects_sensitive_evidence_before_writing(tmp_path, field, value):
    workspace = build_workspace(tmp_path)
    evidence = {"failed": [value]} if field == "verification" else value
    with pytest.raises(implementation_state.StateError) as error:
        _integrate(workspace, _verified_state(), **{field: evidence})
    assert "private-value" not in str(error.value)
    assert not (workspace / report.REPORT_PATH).exists()


def test_integration_rejects_sensitive_commits_before_saving_state(tmp_path):
    workspace = build_workspace(tmp_path)
    state = _verified_state()
    state["tickets"]["T001"]["commit"] = "run checks --token private-value"
    with pytest.raises(implementation_state.StateError, match="sensitive"):
        _integrate(workspace, state)
    assert not implementation_state.state_path(workspace).exists()
    assert not (workspace / report.REPORT_PATH).exists()
