"""Explicit, target-bound operations from the tracker command palette."""
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Request:
    target: str
    args: tuple[str, ...]
    effect: str


def prepare(parts: list[str], selected: str | None) -> Request | None:
    if parts == ["start"]:
        return Request("Current project", ("agents", "start"), "Start Codex in a new tmux server")
    if len(parts) == 2 and re.fullmatch("[a-f0-9]{32}", parts[1]):
        action, task = parts
        effects = {
            "cancel": "Cancel this handoff",
            "retry": "Start a new, potentially billable handoff",
            "continue": "Start Codex with this private result",
            "delete": "Permanently delete this task and its result",
            "reconcile": "Recheck the interrupted worker and provider",
        }
        if action in effects:
            return Request(task, ("handoff", action, task), effects[action])
    if not selected or not re.fullmatch("[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}", selected):
        return None
    if parts == ["resume"]:
        return Request(selected, ("agents", "resume", selected), "Resume this Codex session")
    if parts == ["handoff"]:
        return Request(selected, ("handoff", "create", selected),
                       "Send source context to Codex for a potentially billable handoff")
    if len(parts) == 2 and parts[0] == "stop" and re.fullmatch("[a-f0-9]{32}", parts[1]):
        return Request(selected, ("agents", "stop", parts[1], "--session", selected),
                       "Request idle exit for run " + parts[1])
    return None


def execute(request: Request, project: Path) -> str:
    try:
        result = subprocess.run(
            [sys.executable, "-P", "-m", "sek", *request.args, "--confirm"],
            cwd=project, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45,
        )
        if result.returncode:
            return result.stderr.strip().removeprefix("Error: ") or "Operation failed"
        data = json.loads(result.stdout)
        if data.get("attach"):
            return data["attach"]
        if data.get("deleted"):
            return "Deleted " + data["deleted"]
        return " ".join(str(data[k]) for k in ("state", "task") if k in data)
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, AttributeError):
        return "Outcome unknown. Inspect the run or task before retrying."
