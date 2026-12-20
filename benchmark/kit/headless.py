"""Run one case with ``opencode run`` in a temporary, skill-isolated home."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

from .case import Case
from .errors import PreparationError
from .plugin import Plugin, skill_marker, user_invoked
from .scratch import create as create_scratch


@dataclass(frozen=True)
class HeadlessOutcome:
    case: str
    workspace: Path
    prompt: str
    stdout: str
    stderr: str
    report: str
    returncode: int
    elapsed: float
    reason: str
    session_id: str | None
    session: dict | None
    skill_calls: int
    skill_loaded: bool | None
    tokens: dict | None
    cost: float | None


def _kill_group(process: subprocess.Popen[str]) -> None:
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()


def _events(stdout: str) -> Iterator[dict]:
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def _session_id(events: list[dict]) -> str | None:
    for event in events:
        session_id = event.get("sessionID")
        if session_id:
            return str(session_id)
    return None


def _export_session(
    session_id: str, workspace: Path, env: dict[str, str]
) -> dict | None:
    try:
        completed = subprocess.run(
            ["opencode", "--standalone", "session", "export", session_id],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _report_from_session(session: dict) -> str:
    parts: list[str] = []
    for message in session.get("messages", []):
        if message.get("type") != "assistant":
            continue
        for item in message.get("content", []):
            if item.get("type") == "text":
                parts.append(str(item.get("text", "")))
    return "\n".join(parts).strip()


def _report_from_events(events: list[dict]) -> str:
    parts: list[str] = []
    for event in events:
        if event.get("type") != "text":
            continue
        part = event.get("part", {})
        if part.get("type") == "text":
            parts.append(str(part.get("text", "")))
    return "\n".join(parts).strip()


def _tokens_from_events(events: list[dict]) -> dict | None:
    for event in reversed(events):
        if event.get("type") == "step_finish":
            tokens = event.get("part", {}).get("tokens")
            if isinstance(tokens, dict):
                return tokens
    return None


def _skill_evidence(
    events: list[dict], session: dict | None, marker: str
) -> tuple[int, bool | None]:
    if session is not None:
        calls = 0
        loaded = False
        for message in session.get("messages", []):
            has_marker = marker in json.dumps(message, ensure_ascii=False)
            content = message.get("content")
            if isinstance(content, list):
                for item in content:
                    if item.get("type") == "tool" and item.get("name") == "skill":
                        calls += 1
                    if marker in json.dumps(item, ensure_ascii=False):
                        has_marker = True
            if has_marker:
                loaded = True
        if loaded and calls == 0:
            calls = 1
        return calls, loaded

    calls = 0
    loaded = False
    seen = False
    for event in events:
        serialized = json.dumps(event, ensure_ascii=False)
        has_marker = marker in serialized
        part = event.get("part", {})
        if event.get("type") == "tool_use" and (
            part.get("tool") == "skill" or has_marker
        ):
            seen = True
            calls += 1
        if has_marker:
            seen = True
            loaded = True
    if loaded and calls == 0:
        calls = 1
    return (calls, loaded) if seen else (0, None)


def run(
    case: Case,
    plugin: Plugin,
    *,
    arm: str = "on",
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
    if arm == "on" and case.load == "force":
        prompt = f"@{plugin.skill} {prompt}"

    command = [
        "opencode",
        "run",
        "--auto",
        "--standalone",
        "--archived",
        "--format",
        "json",
    ]
    if case.model:
        command += ["--model", case.model]
    if arm == "on" and case.load == "force" and user_invoked(plugin.skill):
        command += ["--file", f".opencode/skills/{plugin.skill}/SKILL.md"]
    command.append(prompt)

    scratch = create_scratch()
    started = time.monotonic()
    reason = "done"
    stdout = ""
    stderr = ""
    code = 0
    try:
        try:
            process = subprocess.Popen(
                command,
                cwd=workspace,
                env=scratch.env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
        except FileNotFoundError as exc:
            return HeadlessOutcome(
                case=case.id,
                workspace=workspace,
                prompt=prompt,
                stdout="",
                stderr=str(exc),
                report="",
                returncode=127,
                elapsed=time.monotonic() - started,
                reason="not-ready",
                session_id=None,
                session=None,
                skill_calls=0,
                skill_loaded=None,
                tokens=None,
                cost=None,
            )

        try:
            stdout, stderr = process.communicate(
                timeout=case.budget_seconds
            )
            code = process.returncode
        except subprocess.TimeoutExpired:
            _kill_group(process)
            stdout, stderr = process.communicate()
            code = 124
            reason = "budget"

        if reason == "done" and code != 0:
            reason = "error"

        events = list(_events(stdout))
        session_id = _session_id(events)
        session = (
            _export_session(session_id, workspace, scratch.env)
            if session_id
            else None
        )
        report = (
            _report_from_session(session)
            if session is not None
            else _report_from_events(events)
        )
        if not report and not stdout.lstrip().startswith("{"):
            report = stdout

        skill_calls, skill_loaded = _skill_evidence(
            events, session, skill_marker(plugin.skill)
        )
        info = (session or {}).get("info", {})
        tokens = info.get("tokens") or _tokens_from_events(events)
        cost = info.get("cost")

        elapsed = time.monotonic() - started
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            (keep / "stdout.log").write_text(stdout, encoding="utf-8")
            (keep / "stderr.log").write_text(stderr, encoding="utf-8")
            (keep / "report.md").write_text(report, encoding="utf-8")
            if session is not None:
                (keep / "session.json").write_text(
                    json.dumps(session, indent=2) + "\n", encoding="utf-8"
                )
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
            report=report,
            returncode=code,
            elapsed=elapsed,
            reason=reason,
            session_id=session_id,
            session=session,
            skill_calls=skill_calls,
            skill_loaded=skill_loaded,
            tokens=tokens,
            cost=cost,
        )
    finally:
        shutil.rmtree(scratch.home, ignore_errors=True)
