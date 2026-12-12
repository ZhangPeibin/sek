"""Run one case with ``opencode run`` in a temporary workspace."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .case import Case
from .plugin import Plugin


@dataclass(frozen=True)
class HeadlessOutcome:
    case: str
    workspace: Path
    prompt: str
    stdout: str
    stderr: str
    returncode: int
    elapsed: float
    reason: str


def run(
    case: Case,
    plugin: Plugin,
    *,
    keep: Path | None = None,
    prepare: Callable[[Path], None] | None = None,
) -> HeadlessOutcome:
    workspace = Path(tempfile.mkdtemp(prefix=f"sek-bench-{case.id}-"))
    if case.fixture is not None and case.fixture.is_dir():
        shutil.copytree(case.fixture, workspace, dirs_exist_ok=True)
    if prepare is not None:
        prepare(workspace)

    prompt = case.prompt
    if case.load == "force":
        prompt = f"@{plugin.skill} {prompt}"

    command = ["opencode", "run", "--auto"]
    if case.model:
        command += ["--model", case.model]
    command.append(prompt)

    started = time.monotonic()
    reason = "done"
    stdout = ""
    stderr = ""
    code = 0
    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=case.budget_seconds,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        code = completed.returncode
    except subprocess.TimeoutExpired as exc:
        reason = "budget"
        code = 124
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr = exc.stderr if isinstance(exc.stderr, str) else ""
    except FileNotFoundError as exc:
        reason = "not-ready"
        code = 127
        stderr = str(exc)

    elapsed = time.monotonic() - started
    if keep is not None:
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "stdout.log").write_text(stdout, encoding="utf-8")
        (keep / "stderr.log").write_text(stderr, encoding="utf-8")
        staged = keep / "workspace"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(workspace, staged)

    return HeadlessOutcome(
        case=case.id,
        workspace=workspace,
        prompt=prompt,
        stdout=stdout,
        stderr=stderr,
        returncode=code,
        elapsed=elapsed,
        reason=reason,
    )
