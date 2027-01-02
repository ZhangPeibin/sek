from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .errors import SekError
from .fs import redact_url


def require_git() -> str:
    binary = shutil.which("git")
    if binary is None:
        raise SekError(1, "git is not installed. Install git and retry.")
    return binary


def run(args: list[str], cwd: Path | None = None, *, options: tuple[str, ...] = ()) -> str:
    binary = require_git()
    completed = subprocess.run(
        [binary, *options, *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        # Git may echo credentials from the source URL in its diagnostics.
        raise SekError(1, f"git {args[0]} failed. Check the rules source and ref.")
    return completed.stdout.strip()


def clone_ref(repo: str, ref: str, destination: Path) -> str:
    if ref.startswith("-"):
        raise SekError(1, "invalid rules_ref: must not start with '-'")
    destination.parent.mkdir(parents=True, exist_ok=True)
    safe_repo = redact_url(repo)
    if safe_repo != repo:
        # Git records the clone URL in reflogs as well as in remote.origin.url.
        run(
            ["clone", "--quiet", "--origin", "origin", "--", repo, str(destination)],
            options=("-c", "core.logAllRefUpdates=false"),
        )
        run(["remote", "set-url", "origin", safe_repo], cwd=destination)
    else:
        run(["clone", "--quiet", "--", repo, str(destination)])
    # A missing ref that names a tracked path must not select the default branch.
    run(["checkout", "--quiet", ref, "--"], cwd=destination)
    return run(["rev-parse", "HEAD"], cwd=destination)
