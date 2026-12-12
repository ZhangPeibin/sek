"""Run one benchmark case in a real OpenCode TUI.

The harness is a scripted user. It types the requirement, then answers what
the screen shows: approvals as text, forms and permission prompts with the
default key. It never changes the agent config, the tools, or the skill.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from principal import APPROVAL
from tui import READY, Session

STATUS_DONE = re.compile(r"^status:\s*done\s*$", re.MULTILINE)
QUIET_SECONDS = 3.0
POLL_SECONDS = 0.5
ACTION_COOLDOWN = 2.0
QUESTION_RETRY = 6.0



class RunError(RuntimeError):
    pass


@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    fixture: Path
    model: str | None
    max_turns: int
    budget_seconds: int = 1800


@dataclass
class Outcome:
    case: str
    done: bool
    reason: str
    text_approvals: int
    form_keys: int
    elapsed: float
    workspace: Path
    log: list[str]


def load_case(case_dir: Path, max_turns: int | None = None) -> Case:
    data = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    return Case(
        id=data["id"],
        prompt=(case_dir / data["prompt"]).read_text(encoding="utf-8").strip(),
        fixture=case_dir / data.get("fixture", "fixture"),
        model=data.get("model"),
        max_turns=max_turns or int(data.get("max_turns", 20)),
        budget_seconds=int(data.get("budget_seconds", 1800)),
    )


def workflow_done(workspace: Path) -> bool:
    for path in workspace.glob(".sek/planning/*/metadata/workflow.yaml"):
        if STATUS_DONE.search(path.read_text(encoding="utf-8")):
            return True
    return False


def _normalize(screen: str) -> str:
    return "\n".join(line.rstrip() for line in screen.splitlines()).strip("\n")


def question_block(screen: str) -> str:
    """Return the text under a '# Questions' header, or ''."""
    marker = "# Questions"
    index = screen.find(marker)
    if index < 0:
        return ""
    lines = [line.strip() for line in screen[index:].splitlines()[1:6]]
    return "\n".join(line for line in lines if line)


def wait_ready(tui: Session, timeout: float = 60.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if READY in tui.capture():
            return True
        time.sleep(POLL_SECONDS)
    return False


def run_case(case: Case, *, keep: Path | None = None) -> Outcome:
    workspace = Path(tempfile.mkdtemp(prefix=f"sek-bench-{case.id}-"))
    if case.fixture.is_dir():
        shutil.copytree(case.fixture, workspace, dirs_exist_ok=True)

    started = time.monotonic()
    deadline = started + case.budget_seconds
    log: list[str] = []
    text_approvals = 0
    form_keys = 0
    done = False
    reason = ""
    model_line = ""
    last_action = 0.0
    current_question = ""
    question_at = 0.0
    question_attempts = 0

    tui = Session(workspace)
    try:
        if not wait_ready(tui):
            reason = "not-ready"
        else:
            for line in tui.capture().splitlines():
                if "Build ·" in line:
                    model_line = line.strip()
                    break
            tui.send_text(case.prompt)
            tui.send_key("Enter")
            log.append(f"=== 0.0s ===\n[user] " + " ".join(case.prompt.split()))

            last = _normalize(tui.capture())
            changed = time.monotonic()
            last_logged = changed
            while time.monotonic() < deadline:
                if workflow_done(workspace):
                    done = True
                    reason = "done"
                    break
                if len(list(workspace.glob(".sek/planning/*/metadata/change-proposals/CP-*.md"))) > 3:
                    reason = "cycles"
                    break
                time.sleep(POLL_SECONDS)
                screen = _normalize(tui.capture())
                now = time.monotonic()

                question = question_block(screen)
                if question and "esc interrupt" in screen:
                    if question != current_question:
                        current_question = question
                        question_at = now
                        question_attempts = 0
                    if (
                        now - question_at >= 3
                        and now - last_action >= QUESTION_RETRY
                        and question_attempts < 2
                    ):
                        question_attempts += 1
                        tui.send_key("Enter")
                        form_keys += 1
                        log.append(f"=== {now - started:.1f}s ===\n[key] Enter (question)")
                        last_action = now
                    continue

                if "Permission required" in screen:
                    if now - last_action >= ACTION_COOLDOWN:
                        tui.send_key("Enter")
                        form_keys += 1
                        log.append(f"=== {now - started:.1f}s ===\n[key] Enter (permission)")
                        last_action = now
                    continue

                if "enter submit" in screen:
                    if now - last_action >= ACTION_COOLDOWN:
                        tui.send_key("Enter")
                        form_keys += 1
                        log.append(f"=== {now - started:.1f}s ===\n[key] Enter (form)")
                        last_action = now
                    continue

                if screen != last:
                    last = screen
                    changed = now
                    if now - last_logged >= 10:
                        log.append(f"=== {now - started:.1f}s ===\n{screen}")
                        last_logged = now
                    continue
                if now - changed < QUIET_SECONDS or now - last_action < ACTION_COOLDOWN:
                    continue

                tui.send_text(APPROVAL)
                tui.send_key("Enter")
                text_approvals += 1
                last_action = now
                log.append(f"=== {now - started:.1f}s ===\n[user] {APPROVAL}")
            else:
                reason = "budget"

            if not done and workflow_done(workspace):
                done = True
                reason = "done"
    finally:
        tui.close()

    elapsed = time.monotonic() - started
    if keep is not None:
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "screen.log").write_text("\n\n".join(log) + "\n", encoding="utf-8")
        staged = keep / "workspace"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(workspace, staged)
        (keep / "summary.json").write_text(
            json.dumps(
                {
                    "case": case.id,
                    "model": model_line or case.model,
                    "done": done,
                    "reason": reason,
                    "text_approvals": text_approvals,
                    "form_keys": form_keys,
                    "elapsed_seconds": round(elapsed, 1),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    return Outcome(
        case=case.id,
        done=done,
        reason=reason,
        text_approvals=text_approvals,
        form_keys=form_keys,
        elapsed=elapsed,
        workspace=workspace,
        log=log,
    )
