#!/usr/bin/env python3
"""Safe worktree and per-ticket commit helpers for the implement workflow."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path


class WorktreeError(RuntimeError):
    """Unsafe or failed Git/worktree operation."""


def _run(args: list[str], cwd: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorktreeError(f"git {' '.join(args)} failed: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise WorktreeError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout


def task_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    if not slug:
        raise WorktreeError("task slug is empty after normalization")
    return slug


def branch_name(slug: str, branch_type: str = "feat") -> str:
    return f"{branch_type}/{task_slug(slug)}"


def parse_worktree_list(output: str) -> list[dict]:
    entries: list[dict] = []
    current: dict | None = None
    for raw in output.splitlines():
        line = raw.strip()
        if not line:
            if current:
                entries.append(current)
                current = None
            continue
        if line.startswith("worktree "):
            if current:
                entries.append(current)
            current = {
                "worktree": line[len("worktree ") :],
                "branch": "",
                "prunable": False,
                "bare": False,
            }
        elif current is not None:
            if line.startswith("branch "):
                current["branch"] = line[len("branch ") :]
            elif line == "prunable" or line.startswith("prunable "):
                current["prunable"] = True
            elif line == "bare":
                current["bare"] = True
    if current:
        entries.append(current)
    return entries


def worktree_entries(repo_root: Path) -> list[dict]:
    output = _run(["worktree", "list", "--porcelain"], repo_root)
    return parse_worktree_list(output)


def _same_path(left: str, right: Path) -> bool:
    try:
        return Path(left).resolve() == right.resolve()
    except OSError:
        return Path(left).absolute() == right.absolute()


def repair_prunable(repo_root: Path) -> list[dict]:
    entries = worktree_entries(repo_root)
    if any(entry.get("prunable") for entry in entries):
        _run(["worktree", "repair"], repo_root)
        entries = worktree_entries(repo_root)
    if any(entry.get("prunable") for entry in entries):
        raise WorktreeError("prunable worktree entry remains after repair; ask the user")
    return entries


def prepare_worktree(
    repo_root: Path,
    slug: str,
    *,
    branch: str | None = None,
) -> Path:
    repo_root = Path(repo_root)
    safe_slug = task_slug(slug)
    target = repo_root / ".worktrees" / safe_slug
    target_branch = branch or branch_name(safe_slug)
    top = Path(_run(["rev-parse", "--show-toplevel"], repo_root).strip())
    entries = repair_prunable(top)
    matching = next(
        (entry for entry in entries if _same_path(entry["worktree"], target)),
        None,
    )
    if matching is not None:
        if matching.get("prunable"):
            raise WorktreeError(f"worktree is prunable: {target}")
        return target
    if target.exists() or target.is_symlink():
        raise WorktreeError(
            f"worktree path already exists but is not registered for this task: {target}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    branches = _run(["branch", "--list", target_branch], top).strip()
    if branches:
        _run(["worktree", "add", str(target), target_branch], top)
    else:
        _run(["worktree", "add", "-b", target_branch, str(target)], top)
    return target


def ticket_commit_message(ticket_id: str, title: str) -> str:
    scope = str(ticket_id).strip().lower()
    if not scope:
        scope = "ticket"
    summary = re.sub(r"\s+", " ", str(title).strip()).rstrip(".").lower()
    if not summary:
        summary = "implement ticket"
    prefix = f"feat({scope}): "
    available = max(1, 72 - len(prefix))
    if len(summary) > available:
        summary = summary[: available - 1].rstrip() + "…"
    return prefix + summary


def commit_verified_ticket(
    worktree: Path,
    ticket_id: str,
    title: str,
) -> str:
    worktree = Path(worktree)
    status = _run(["status", "--porcelain"], worktree)
    if not status.strip():
        raise WorktreeError(f"no changes to commit for {ticket_id}")
    _run(["add", "-A"], worktree)
    _run(
        ["commit", "-m", ticket_commit_message(ticket_id, title)],
        worktree,
    )
    return _run(["rev-parse", "HEAD"], worktree).strip()
