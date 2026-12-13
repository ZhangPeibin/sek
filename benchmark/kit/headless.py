"""Run one case with ``opencode run`` in a temporary workspace."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .case import Case
from .errors import PreparationError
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


def _kill_group(process: subprocess.Popen[str]) -> None:
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()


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
        try:
            prepare(workspace)
        except Exception as exc:  # noqa: BLE001 - classify the failure
            raise PreparationError(str(exc)) from exc

    prompt = case.prompt
    if case.load == "force":
        prompt = f"@{plugin.skill} {prompt}"

    command = ["opencode", "run", "--auto", "--standalone", "--archived"]
    if case.model:
        command += ["--model", case.model]
    command.append(prompt)

    started = time.monotonic()
    reason = "done"
    stdout = ""
    stderr = ""
    code = 0
    try:
        process = subprocess.Popen(
            command,
            cwd=workspace,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        elapsed = time.monotonic() - started
        return HeadlessOutcome(
            case=case.id,
            workspace=workspace,
            prompt=prompt,
            stdout="",
            stderr=str(exc),
            returncode=127,
            elapsed=elapsed,
            reason="not-ready",
        )

    try:
        stdout, stderr = process.communicate(timeout=case.budget_seconds)
        code = process.returncode
    except subprocess.TimeoutExpired:
        _kill_group(process)
        stdout, stderr = process.communicate()
        code = 124
        reason = "budget"

    if reason == "done" and code != 0:
        reason = "error"

    elapsed = time.monotonic() - started
    if keep is not None:
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "stdout.log").write_text(stdout, encoding="utf-8")
        (keep / "stderr.log").write_text(stderr, encoding="utf-8")
        staged = keep / "workspace"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(
            workspace,
            staged,
            ignore=shutil.ignore_patterns(".git"),
        )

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
