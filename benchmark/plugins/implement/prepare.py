"""Prepare the Git repository and optional resume state for implement cases."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

SLUG = "cart-discount"
RESUME_CASE = "py-resume-verified-ticket"
FAILED_RESUME_CASE = "py-resume-failed-state-reset"
BASE_DATE = "2026-12-20T00:00:00+00:00"
TICKET_DATE = "2026-12-20T01:00:00+00:00"
REPO_ROOT = Path(__file__).resolve().parents[3]


def _run(args: list[str], cwd: Path, *, date: str | None = None) -> str:
    env = os.environ.copy()
    if date is not None:
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
    completed = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return completed.stdout


def _commit(repo: Path, message: str, date: str) -> str:
    _run(
        ["-c", "commit.gpgsign=false", "commit", "-m", message],
        repo,
        date=date,
    )
    return _run(["rev-parse", "HEAD"], repo).strip()


def _stage_task_definition_scripts(workspace: Path) -> None:
    source = REPO_ROOT / "skills" / "task-definition" / "scripts"
    target = workspace / ".opencode" / "skills" / "task-definition" / "scripts"
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob("*.py")):
        shutil.copy2(path, target / path.name)


def _write_state(workspace: Path, state: dict[str, object]) -> None:
    state_path = (
        workspace
        / ".sek"
        / "planning"
        / SLUG
        / "metadata"
        / "implementation.json"
    )
    state_path.write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )


def _setup_failed_resume(workspace: Path) -> None:
    _write_state(
        workspace,
        {
            "schema": 1,
            "status": "failed",
            "tickets": {
                "T001": {
                    "status": "failed",
                    "attempts": 1,
                    "note": "verification failed in the earlier session",
                }
            },
            "updated_at": "2026-12-20T01:05:00Z",
        },
    )


def _setup_resume(workspace: Path, base: str) -> None:
    worktree = workspace / ".worktrees" / SLUG
    _run(
        ["worktree", "add", "-b", f"feat/{SLUG}", str(worktree), "main"],
        workspace,
    )
    cart = worktree / "app" / "cart.py"
    text = cart.read_text(encoding="utf-8")
    guard = "    if subtotal >= 100:\n        return subtotal\n"
    if guard not in text:
        raise RuntimeError("resume fixture cart guard is missing")
    cart.write_text(text.replace(guard, ""), encoding="utf-8")
    _run(["add", "app/cart.py"], worktree)
    ticket_commit = _commit(
        worktree,
        "feat(t001): apply percentage coupons at every subtotal",
        TICKET_DATE,
    )
    _run(["update-ref", "refs/sek-bench/base", base], workspace)
    _run(["update-ref", "refs/sek-bench/t001", ticket_commit], workspace)
    state = {
        "schema": 1,
        "status": "in-progress",
        "tickets": {
            "T001": {
                "status": "verified",
                "attempts": 0,
                "commit": ticket_commit,
            },
            "T002": {"status": "pending", "attempts": 0},
        },
        "updated_at": "2026-12-20T01:05:00Z",
    }
    _write_state(workspace, state)


def prepare(workspace: Path, case, arm: str) -> None:
    workspace = Path(workspace)
    _run(["init", "-b", "main"], workspace)
    _run(["config", "user.name", "Benchmark"], workspace)
    _run(["config", "user.email", "benchmark@example.com"], workspace)
    _run(["config", "commit.gpgsign", "false"], workspace)
    _stage_task_definition_scripts(workspace)
    _run(["add", "-A"], workspace)
    base = _commit(workspace, "chore: initial fixture", BASE_DATE)
    _run(["update-ref", "refs/sek-bench/base", base], workspace)
    if case.id == RESUME_CASE:
        _setup_resume(workspace, base)
    elif case.id == FAILED_RESUME_CASE:
        _setup_failed_resume(workspace)
