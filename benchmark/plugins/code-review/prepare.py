"""Fetch the pinned PR revisions into the case workspace.

The workspace gets a fresh repository with only the base and reviewed commits.
Fetching the whole history would expose the later fix and make the review a
lookup instead of an analysis.
"""

from __future__ import annotations

import subprocess
from pathlib import Path


def _git(workspace: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=workspace,
        check=True,
        capture_output=True,
        text=True,
    )


def prepare(workspace: Path, case, arm: str) -> None:
    repo = case.repo or {}
    url = repo.get("url")
    base = repo.get("base")
    reviewed = repo.get("reviewed")
    if not (url and base and reviewed):
        raise RuntimeError(
            "code-review case needs repo.url, repo.base, and repo.reviewed"
        )

    _git(workspace, "init")
    _git(workspace, "remote", "add", "origin", url)
    for revision in dict.fromkeys((base, reviewed)):
        _git(workspace, "fetch", "--depth", "1", "origin", revision)
    _git(workspace, "checkout", "--detach", reviewed)
    _git(workspace, "config", "user.email", "benchmark@example.com")
    _git(workspace, "config", "user.name", "benchmark")
