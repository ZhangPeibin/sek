"""Drive one OpenCode session through `opencode run --format json`.

One turn is one CLI call. The session ID ties the calls together, so the
generator sees the same conversation across approvals.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


class AdapterError(RuntimeError):
    pass


@dataclass(frozen=True)
class Turn:
    session_id: str
    text: str
    tokens: dict[str, int]
    cost: float
    events: tuple[dict, ...] = ()


def _events(stdout: str) -> list[dict]:
    events: list[dict] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events


def run_turn(
    prompt: str,
    *,
    cwd: Path,
    model: str,
    session_id: str | None = None,
    agent: str = "build",
    auto: bool = True,
    timeout: int = 900,
) -> Turn:
    command = [
        "opencode",
        "run",
        "--format",
        "json",
        "--archived",
        "--model",
        model,
        "--agent",
        agent,
    ]
    if session_id:
        command += ["--session", session_id]
    if auto:
        command.append("--auto")
    command.append(prompt)

    completed = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=timeout
    )
    events = _events(completed.stdout)
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout).strip().splitlines()[-5:]
        raise AdapterError(
            f"opencode exited {completed.returncode}: {' / '.join(tail)}"
        )

    texts = [event["part"]["text"] for event in events if event.get("type") == "text"]
    session = session_id or next(
        (event["sessionID"] for event in events if event.get("sessionID")), None
    )
    if session is None:
        raise AdapterError("no session ID in the output; check the opencode version")

    tokens = {"input": 0, "output": 0, "reasoning": 0}
    cost = 0.0
    for event in events:
        if event.get("type") != "step_finish":
            continue
        part = event.get("part", {})
        counts = part.get("tokens", {})
        for key in tokens:
            tokens[key] += int(counts.get(key, 0) or 0)
        cost += float(part.get("cost", 0) or 0)

    return Turn(session, "\n".join(texts).strip(), tokens, cost, tuple(events))
