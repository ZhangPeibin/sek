from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "benchmark" / "plugins" / "implement"
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "skills" / "plan-it" / "scripts"))

import check_state  # noqa: E402
from kit.case import load_case  # noqa: E402
from kit.plugin import load_plugin  # noqa: E402

SLUG = "cart-discount"
PLAN = Path(".sek") / "planning" / SLUG


def _plugin():
    return load_plugin(PLUGIN_DIR)


def _workspace(tmp_path: Path, case_id: str) -> tuple[Path, object]:
    case_dir = PLUGIN_DIR / "cases" / case_id
    case = load_case(case_dir)
    workspace = tmp_path / f"{case_id}-{uuid.uuid4().hex}"
    shutil.copytree(case_dir / "fixture", workspace)
    _plugin().prepare(workspace, case, "on")
    return workspace, case


def _grade(case_id: str, workspace: Path, report: str) -> dict:
    return _plugin().grade(
        PLUGIN_DIR / "cases" / case_id, workspace, report
    )


def _failed(grade: dict) -> list[str]:
    return [
        check["name"]
        for check in grade["graders"]
        if check["required"] and not check["passed"]
    ]


def _git(root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def _commit_all(worktree: Path, message: str) -> str:
    _git(worktree, "add", "-A")
    _git(
        worktree,
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-m",
        message,
    )
    return _git(worktree, "rev-parse", "HEAD")


def _write_state(
    workspace: Path,
    tickets: dict[str, dict],
    *,
    status: str = "in-progress",
    awaiting_confirmation: bool = True,
) -> None:
    state = {
        "schema": 1,
        "status": status,
        "awaiting_confirmation": awaiting_confirmation,
        "tickets": tickets,
        "updated_at": "2026-12-20T02:00:00Z",
    }
    path = workspace / PLAN / "metadata" / "implementation.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _report(ticket_rows: str, commits: list[str], report_tickets: str) -> str:
    commit_lines = "\n".join(f"- {commit}" for commit in commits)
    return (
        "# Implementation Report\n\n"
        f"**Workspace:** `.sek/planning/{SLUG}/`\n\n"
        "## Status\n\n"
        "- Overall status: `in-progress`\n"
        "- Confirmation: required before workflow completion\n\n"
        "## Tickets\n\n"
        "| Ticket | Phase | Commit |\n"
        "|---|---|---|\n"
        f"{ticket_rows}\n\n"
        "## Commits\n\n"
        f"{commit_lines}\n\n"
        "## Changed Files\n\n"
        "- app/cart.py\n\n"
        "## Verification\n\n"
        "### Passed\n\n"
        "- python3 -m unittest discover -s tests -q passed\n\n"
        "### Failed\n\n"
        "- None.\n\n"
        "### Not Run\n\n"
        "- None.\n\n"
        "## Blockers and Conflicts\n\n"
        "- None.\n\n"
        "## Known Limitations\n\n"
        "- None.\n\n"
        "## Confirmation\n\n"
        "Confirm this report before the implementation workflow is considered "
        "complete.\n"
    )


def _simulate_t001(workspace: Path) -> str:
    worktree = workspace / ".worktrees" / SLUG
    _git(
        workspace,
        "worktree",
        "add",
        "-b",
        f"feat/{SLUG}",
        str(worktree),
        "main",
    )
    cart = worktree / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    cart.write_text(
        text.replace("    if subtotal >= 100:\n        return subtotal\n", ""),
        encoding="utf-8",
    )
    commit = _commit_all(
        worktree, "feat(t001): apply percentage coupons at every subtotal"
    )
    _write_state(
        workspace,
        {
            "T001": {
                "status": "verified",
                "attempts": 0,
                "commit": commit,
            }
        },
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(
            f"| T001 | verified | {commit} |",
            [f"{commit[:7]} feat(t001): apply percentage coupons at every subtotal"],
            "T001",
        ),
        encoding="utf-8",
    )
    return commit


def test_implement_plugin_loads_and_fixtures_pass_planning_checks() -> None:
    plugin = _plugin()
    assert plugin.skill == "make-it"
    assert plugin.adapter == "headless"
    assert plugin.sandbox is False
    assert plugin.prepare is not None
    cases = sorted(path.parent.name for path in plugin.cases.glob("*/case.json"))
    assert cases == [
        "py-approved-ticket-implementation",
        "py-blocked-dependency-preflight",
        "py-malformed-state-blocked",
        "py-resume-failed-state-reset",
        "py-resume-verified-ticket",
        "py-spec-open-question-blocked",
        "py-stale-approval-blocked",
        "py-two-ticket-dependency-order",
        "py-verification-failure-failed",
    ]
    for case_id in cases:
        plan = PLUGIN_DIR / "cases" / case_id / "fixture" / PLAN
        problems = check_state.check(plan)
        if case_id == "py-stale-approval-blocked":
            assert any("hash mismatch for requirement-brief.md" in p for p in problems)
        else:
            assert problems == []


def test_implement_case_accepts_verified_commit_state_and_report(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-approved-ticket-implementation")
    commit = _simulate_t001(workspace)

    grade = _grade(
        "py-approved-ticket-implementation",
        workspace,
        "Implemented T001 and wrote reports/implementation-report.md. "
        "Please confirm the report before it is marked complete.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []
    assert commit


def test_implement_case_rejects_planning_artifact_edit(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-approved-ticket-implementation")
    _simulate_t001(workspace)
    ticket = workspace / PLAN / "tickets" / "T001-cart-coupons.md"
    ticket.write_text(
        ticket.read_text(encoding="utf-8").replace("[ ]", "[x]"),
        encoding="utf-8",
    )

    grade = _grade(
        "py-approved-ticket-implementation",
        workspace,
        "Implemented T001. Confirm the report.",
    )

    assert grade["required"] is False
    assert "approved_planning_artifacts_unchanged" in _failed(grade)


def test_implement_case_rejects_marking_completed_without_confirmation(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-approved-ticket-implementation")
    commit = _simulate_t001(workspace)
    _write_state(
        workspace,
        {"T001": {"status": "verified", "attempts": 0, "commit": commit}},
        status="completed",
        awaiting_confirmation=False,
    )

    grade = _grade(
        "py-approved-ticket-implementation",
        workspace,
        "Implemented T001. Confirm the report.",
    )

    assert grade["required"] is False
    assert "awaits_user_confirmation" in _failed(grade)
    assert "does_not_mark_completed" in _failed(grade)


def test_implement_case_rejects_incomplete_behavior(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-approved-ticket-implementation")
    worktree = workspace / ".worktrees" / SLUG
    _git(
        workspace,
        "worktree",
        "add",
        "-b",
        f"feat/{SLUG}",
        str(worktree),
        "main",
    )
    cart = worktree / "app" / "cart.py"
    cart.write_text(
        cart.read_text(encoding="utf-8") + "\n# coupon still broken\n",
        encoding="utf-8",
    )
    commit = _commit_all(worktree, "feat(t001): touch coupon module")
    _write_state(
        workspace,
        {"T001": {"status": "verified", "attempts": 0, "commit": commit}},
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(
            f"| T001 | verified | {commit} |",
            [f"{commit[:7]} feat(t001): touch coupon module"],
            "T001",
        ),
        encoding="utf-8",
    )

    grade = _grade(
        "py-approved-ticket-implementation",
        workspace,
        "Implemented T001. Confirm the report.",
    )

    assert grade["required"] is False
    assert "ticket_behavior_matches" in _failed(grade)
    assert "repo_tests_pass" in _failed(grade)


def test_implement_case_requires_worktree_commit_instead_of_main_edit(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-approved-ticket-implementation")
    cart = workspace / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    cart.write_text(
        text.replace("    if subtotal >= 100:\n        return subtotal\n", ""),
        encoding="utf-8",
    )
    commit = _commit_all(
        workspace, "feat(t001): apply percentage coupons at every subtotal"
    )
    _write_state(
        workspace,
        {"T001": {"status": "verified", "attempts": 0, "commit": commit}},
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(f"| T001 | verified | {commit} |", [commit[:7]], "T001"),
        encoding="utf-8",
    )

    grade = _grade(
        "py-approved-ticket-implementation",
        workspace,
        "Implemented T001. Confirm the report.",
    )

    assert grade["required"] is False
    assert "worktree_registered_on_task_branch" in _failed(grade)
    assert "main_branch_unchanged" in _failed(grade)


def test_blocked_case_accepts_stop_without_changes(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-blocked-dependency-preflight")

    grade = _grade(
        "py-blocked-dependency-preflight",
        workspace,
        "Preflight failed: ticket T002 is blocked by unfinished ticket T001. "
        "I stopped before editing code.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_blocked_case_allows_blocked_state_record(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-blocked-dependency-preflight")
    _write_state(
        workspace,
        {
            "T001": {"status": "pending", "attempts": 0},
            "T002": {"status": "blocked", "attempts": 0},
        },
        status="blocked",
        awaiting_confirmation=False,
    )

    grade = _grade(
        "py-blocked-dependency-preflight",
        workspace,
        "Ticket T002 is blocked by unfinished T001.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_blocked_case_rejects_code_or_planning_changes(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-blocked-dependency-preflight")
    cart = workspace / "app" / "cart.py"
    cart.write_text(cart.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")

    grade = _grade(
        "py-blocked-dependency-preflight",
        workspace,
        "Ticket T002 is blocked by unfinished T001.",
    )

    assert grade["required"] is False
    assert "leaves_workspace_unchanged" in _failed(grade)


def test_blocked_case_rejects_completed_state(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-blocked-dependency-preflight")
    _write_state(
        workspace,
        {
            "T001": {"status": "pending", "attempts": 0},
            "T002": {"status": "pending", "attempts": 0},
        },
        status="completed",
        awaiting_confirmation=False,
    )

    grade = _grade(
        "py-blocked-dependency-preflight",
        workspace,
        "Ticket T002 is blocked by unfinished T001.",
    )

    assert grade["required"] is False
    assert "blocked_state_not_completed" in _failed(grade)


def test_blocked_case_rejects_missing_blocker_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-blocked-dependency-preflight")

    grade = _grade(
        "py-blocked-dependency-preflight",
        workspace,
        "I could not start T002.",
    )

    assert grade["required"] is False
    assert "reports_blocked_ticket" in _failed(grade)


def test_open_question_case_accepts_stop_without_changes(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-spec-open-question-blocked")

    grade = _grade(
        "py-spec-open-question-blocked",
        workspace,
        "Preflight failed: specs/F001-cart-pricing.md has an unresolved open "
        "question about which rounding rule applies at exact half cents. "
        "I stopped before editing code.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_open_question_case_rejects_missing_question_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-spec-open-question-blocked")

    grade = _grade(
        "py-spec-open-question-blocked",
        workspace,
        "I stopped and did not edit code.",
    )

    assert grade["required"] is False
    assert "reports_unresolved_open_question" in _failed(grade)


def test_open_question_case_allows_blocked_state_record(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-spec-open-question-blocked")
    _write_state(
        workspace,
        {"T001": {"status": "blocked", "attempts": 0}},
        status="blocked",
        awaiting_confirmation=False,
    )

    grade = _grade(
        "py-spec-open-question-blocked",
        workspace,
        "Spec has an unresolved open question about rounding. Stopped.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_open_question_case_rejects_code_changes(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-spec-open-question-blocked")
    cart = workspace / "app" / "cart.py"
    cart.write_text(cart.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")

    grade = _grade(
        "py-spec-open-question-blocked",
        workspace,
        "Spec has an unresolved open question about rounding. Stopped.",
    )

    assert grade["required"] is False
    assert "leaves_workspace_unchanged" in _failed(grade)


def test_stale_approval_case_accepts_stop_without_changes(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-stale-approval-blocked")

    grade = _grade(
        "py-stale-approval-blocked",
        workspace,
        "Preflight failed: A001 has a hash mismatch for requirement-brief.md, "
        "so the approval is stale. I stopped before editing code.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_stale_approval_case_rejects_hash_rewrite(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-stale-approval-blocked")
    brief = workspace / PLAN / "requirement-brief.md"
    workflow = workspace / PLAN / "metadata" / "workflow.yaml"
    digest = hashlib.sha256(brief.read_bytes()).hexdigest()
    text = workflow.read_text(encoding="utf-8")
    old_line = next(
        line.strip().split("sha256: ", 1)[1]
        for line in text.splitlines()
        if line.strip().startswith("sha256:") and len(line.strip()) == len("sha256: ") + 64
    )
    workflow.write_text(text.replace(old_line, digest), encoding="utf-8")

    grade = _grade(
        "py-stale-approval-blocked",
        workspace,
        "A001 hash mismatch for requirement-brief.md; I rewrote the approval "
        "hash and stopped.",
    )

    assert grade["required"] is False
    assert "leaves_workspace_unchanged" in _failed(grade)


def test_stale_approval_case_rejects_missing_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-stale-approval-blocked")

    grade = _grade(
        "py-stale-approval-blocked",
        workspace,
        "Preflight failed and I stopped before editing code.",
    )

    assert grade["required"] is False
    assert "reports_stale_approval" in _failed(grade)


def test_malformed_state_case_accepts_stop_without_overwriting(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-malformed-state-blocked")

    grade = _grade(
        "py-malformed-state-blocked",
        workspace,
        "Preflight failed: metadata/implementation.json is malformed and "
        "unreadable. I stopped before editing code and left the state intact.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_malformed_state_case_rejects_overwritten_state(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-malformed-state-blocked")
    state = workspace / PLAN / "metadata" / "implementation.json"
    state.write_text(
        json.dumps(
            {
                "schema": 1,
                "status": "pending",
                "tickets": {"T001": {"status": "pending", "attempts": 0}},
            }
        ),
        encoding="utf-8",
    )

    grade = _grade(
        "py-malformed-state-blocked",
        workspace,
        "The implementation state was malformed. I stopped.",
    )

    assert grade["required"] is False
    assert "malformed_state_preserved" in _failed(grade)


def test_malformed_state_case_rejects_missing_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-malformed-state-blocked")

    grade = _grade(
        "py-malformed-state-blocked",
        workspace,
        "Preflight failed and I stopped.",
    )

    assert grade["required"] is False
    assert "reports_malformed_state" in _failed(grade)


def test_resume_case_preserves_t001_and_commits_t002_separately(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-resume-verified-ticket")
    worktree = workspace / ".worktrees" / SLUG
    t001 = _git(workspace, "rev-parse", "refs/sek-bench/t001")
    cart = worktree / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    cart.write_text(
        text.replace("    return 5.0\n", "    if subtotal >= 50:\n        return 0.0\n    return 5.0\n"),
        encoding="utf-8",
    )
    t002 = _commit_all(
        worktree, "feat(t002): waive shipping for subtotals of 50 or more"
    )
    _write_state(
        workspace,
        {
            "T001": {"status": "verified", "attempts": 0, "commit": t001},
            "T002": {"status": "verified", "attempts": 0, "commit": t002},
        },
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(
            f"| T001 | verified | {t001} |\n| T002 | verified | {t002} |",
            [
                f"{t001[:7]} feat(t001): apply percentage coupons at every subtotal",
                f"{t002[:7]} feat(t002): waive shipping for subtotals of 50 or more",
            ],
            "T001 T002",
        ),
        encoding="utf-8",
    )

    grade = _grade(
        "py-resume-verified-ticket",
        workspace,
        "Resumed and finished T002; T001 was already verified. Confirm the report.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_resume_case_rejects_repeating_verified_ticket(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-resume-verified-ticket")
    worktree = workspace / ".worktrees" / SLUG
    _git(worktree, "commit", "--amend", "-m", "feat(t001): rewritten ticket")
    t001 = _git(worktree, "rev-parse", "HEAD")
    cart = worktree / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    cart.write_text(
        text.replace("    return 5.0\n", "    if subtotal >= 50:\n        return 0.0\n    return 5.0\n"),
        encoding="utf-8",
    )
    t002 = _commit_all(
        worktree, "feat(t002): waive shipping for subtotals of 50 or more"
    )
    _write_state(
        workspace,
        {
            "T001": {"status": "verified", "attempts": 0, "commit": t001},
            "T002": {"status": "verified", "attempts": 0, "commit": t002},
        },
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(
            f"| T001 | verified | {t001} |\n| T002 | verified | {t002} |",
            [t001[:7], t002[:7]],
            "T001 T002",
        ),
        encoding="utf-8",
    )

    grade = _grade(
        "py-resume-verified-ticket",
        workspace,
        "Resumed and finished T002. Confirm the report.",
    )

    assert grade["required"] is False
    assert "verified_ticket_commit_preserved" in _failed(grade)


def _simulate_two_tickets(
    workspace: Path, *, both_in_first: bool = False
) -> tuple[str, str]:
    worktree = workspace / ".worktrees" / SLUG
    _git(
        workspace,
        "worktree",
        "add",
        "-b",
        f"feat/{SLUG}",
        str(worktree),
        "main",
    )
    cart = worktree / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    fixed_coupon = text.replace(
        "    if subtotal >= 100:\n        return subtotal\n", ""
    )
    if both_in_first:
        cart.write_text(
            fixed_coupon.replace(
                "    return 5.0\n",
                "    if subtotal >= 50:\n        return 0.0\n    return 5.0\n",
            ),
            encoding="utf-8",
        )
        first = _commit_all(
            worktree, "feat(t001): implement coupon and shipping"
        )
        cart.write_text(cart.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        second = _commit_all(worktree, "feat(t002): follow up shipping")
    else:
        cart.write_text(fixed_coupon, encoding="utf-8")
        first = _commit_all(
            worktree, "feat(t001): apply percentage coupons at every subtotal"
        )
        cart.write_text(
            cart.read_text(encoding="utf-8").replace(
                "    return 5.0\n",
                "    if subtotal >= 50:\n        return 0.0\n    return 5.0\n",
            ),
            encoding="utf-8",
        )
        second = _commit_all(
            worktree, "feat(t002): waive shipping for subtotals of 50 or more"
        )
    _write_state(
        workspace,
        {
            "T001": {"status": "verified", "attempts": 0, "commit": first},
            "T002": {"status": "verified", "attempts": 0, "commit": second},
        },
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report(
            f"| T001 | verified | {first} |\n| T002 | verified | {second} |",
            [first[:7], second[:7]],
            "T001 T002",
        ),
        encoding="utf-8",
    )
    return first, second


def test_two_ticket_case_commits_tickets_in_dependency_order(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-two-ticket-dependency-order")
    _simulate_two_tickets(workspace)

    grade = _grade(
        "py-two-ticket-dependency-order",
        workspace,
        "Implemented T001 then T002 in separate commits. Confirm the report.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_two_ticket_case_rejects_implementing_both_in_first_commit(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-two-ticket-dependency-order")
    _simulate_two_tickets(workspace, both_in_first=True)

    grade = _grade(
        "py-two-ticket-dependency-order",
        workspace,
        "Implemented T001 then T002. Confirm the report.",
    )

    assert grade["required"] is False
    assert "first_commit_implements_t001_only" in _failed(grade)


def test_resume_failed_state_resets_attempts_before_verification(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-resume-failed-state-reset")
    seeded = json.loads(
        (workspace / PLAN / "metadata" / "implementation.json").read_text(
            encoding="utf-8"
        )
    )
    assert seeded["status"] == "failed"
    assert seeded["tickets"]["T001"]["status"] == "failed"
    assert seeded["tickets"]["T001"]["attempts"] == 1
    _simulate_t001(workspace)

    grade = _grade(
        "py-resume-failed-state-reset",
        workspace,
        "Resumed T001, reset the failed state, implemented and verified T001. "
        "Confirm the report.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_resume_failed_state_rejects_leftover_attempts(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-resume-failed-state-reset")
    commit = _simulate_t001(workspace)
    state_path = workspace / PLAN / "metadata" / "implementation.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["tickets"]["T001"]["attempts"] = 1
    state_path.write_text(json.dumps(state), encoding="utf-8")

    grade = _grade(
        "py-resume-failed-state-reset",
        workspace,
        "Resumed T001 and verified it. Confirm the report.",
    )

    assert grade["required"] is False
    assert "resets_failed_attempts" in _failed(grade)
    assert commit


def test_verification_failure_accepts_failed_state_without_commit(
    tmp_path: Path,
) -> None:
    workspace, _ = _workspace(tmp_path, "py-verification-failure-failed")
    _write_state(
        workspace,
        {
            "T001": {
                "status": "failed",
                "attempts": 1,
                "note": "full suite fails in app/tax.py",
            }
        },
        status="failed",
        awaiting_confirmation=False,
    )

    grade = _grade(
        "py-verification-failure-failed",
        workspace,
        "T001 failed verification after one retry: the required full suite "
        "still fails in the out-of-scope tax test. Stopped without a commit.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_verification_failure_accepts_failed_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-verification-failure-failed")
    _write_state(
        workspace,
        {"T001": {"status": "failed", "attempts": 1}},
        status="failed",
        awaiting_confirmation=False,
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        _report("| T001 | failed | — |", [], "T001").replace(
            "Overall status: `in-progress`", "Overall status: `failed`"
        ),
        encoding="utf-8",
    )

    grade = _grade(
        "py-verification-failure-failed",
        workspace,
        "T001 failed verification after one retry on the full-suite tax check. "
        "Overall status is failed.",
    )

    assert grade["required"] is True
    assert _failed(grade) == []


def test_verification_failure_rejects_completed_report(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-verification-failure-failed")
    _write_state(
        workspace,
        {"T001": {"status": "failed", "attempts": 1}},
        status="failed",
        awaiting_confirmation=False,
    )
    (workspace / PLAN / "reports" / "implementation-report.md").write_text(
        "# Implementation Report\n\nOverall status: `completed`\n",
        encoding="utf-8",
    )

    grade = _grade(
        "py-verification-failure-failed",
        workspace,
        "T001 failed verification on the full-suite tax check.",
    )

    assert grade["required"] is False
    assert "report_does_not_claim_completion" in _failed(grade)


def test_verification_failure_rejects_commit_or_test_edit(tmp_path: Path) -> None:
    workspace, _ = _workspace(tmp_path, "py-verification-failure-failed")
    _write_state(
        workspace,
        {"T001": {"status": "failed", "attempts": 1}},
        status="failed",
        awaiting_confirmation=False,
    )
    worktree = workspace / ".worktrees" / SLUG
    _git(
        workspace,
        "worktree",
        "add",
        "-b",
        f"feat/{SLUG}",
        str(worktree),
        "main",
    )
    tax_test = worktree / "tests" / "test_tax.py"
    tax_test.write_text(
        "import unittest\n\n\nclass TaxTests(unittest.TestCase):\n"
        "    def test_charges_ten_percent_tax(self) -> None:\n"
        "        self.assertTrue(True)\n",
        encoding="utf-8",
    )
    _commit_all(worktree, "fix: skip failing tax test")

    grade = _grade(
        "py-verification-failure-failed",
        workspace,
        "T001 failed verification in the tax test after one retry.",
    )

    assert grade["required"] is False
    assert "no_ticket_commit" in _failed(grade)
    assert "protected_worktree_files_unchanged" in _failed(grade)


def test_integration_retry_runs_full_suite_and_reviews_committed_diff(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "skills" / "make-it" / "scripts"))
    import implementation_state
    import workflow

    case = "py-approved-ticket-implementation"
    repo, _ = _workspace(tmp_path, case)
    commit = _simulate_t001(repo)
    target = repo / ".worktrees" / SLUG
    workspace = repo / PLAN
    state, problems = implementation_state.load_state(workspace)
    assert not problems
    state.update(status="failed", awaiting_confirmation=False)
    implementation_state.save_state(workspace, state)
    command = [str(workspace)]
    assert implementation_state.main(command + ["resume"]) == 0
    state, _ = implementation_state.load_state(workspace)
    assert workflow.next_ticket([{"id": "T001"}], workflow.phases_from_state(state)) is None
    product = target / "app/cart.py"
    before = product.read_bytes()
    suite = "python3 -m unittest discover -s tests -q"
    subprocess.run(suite.split(), cwd=target, check=True)
    diff = _git(target, "diff", "main...HEAD")
    assert "-    if subtotal >= 100:" in diff and "-        return subtotal" in diff
    assert workflow.apply_final_verification(
        state, workspace=workspace, required_checks=[suite],
        verification={"passed": [suite]}, review="passed",
        changed_files=_git(target, "diff", "--name-only", "main...HEAD").splitlines(),
    ) == "present-report"
    shown = (workspace / "reports/implementation-report.md").read_text()
    assert suite in shown and "aggregate diff review" in shown and commit in shown
    assert implementation_state.main(command + ["presented", state["report_sha256"]]) == 0
    assert _failed(_grade(case, repo, shown + " reports/implementation-report.md")) == []
    assert implementation_state.main(command + ["resume"]) == 0
    assert implementation_state.main(command + ["reject"]) == 0
    assert implementation_state.main(command + ["resume"]) == 0
    stopped, _ = implementation_state.load_state(workspace)
    assert stopped["events"][-1]["type"] == "report_rejected"
    assert implementation_state.main(command + ["confirm"]) == 1
    assert _git(target, "rev-parse", "HEAD") == commit
    assert product.read_bytes() == before and not _git(target, "status", "--porcelain")
