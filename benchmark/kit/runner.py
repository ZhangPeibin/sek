"""Drive one case: start the agent, poll the screen, apply the policy.

The loop knows about budgets, quiet screens, and recording. It does not know
what a finished workflow looks like; the benchmark's `Bench` decides that.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from .case import Case
from .errors import PreparationError
from .host import OPENCODE, Host
from .recorder import Recorder
from .session import POLL_SECONDS, Session, normalize
from .turn import Action, Turn


STALL_SECONDS = 900.0
SPINNER_RE = re.compile(r"[\u2800-\u28ff\u25a0-\u25ff\u2590-\u259f]")
MENTION_RE = re.compile(r"^(@[a-z0-9][a-z0-9-]*)\s+(.*)$", re.DOTALL)


def _submit_prompt(tui: Session, prompt: str) -> None:
    """Type the prompt, accepting a leading @skill mention from the popup.

    Plain text `@name` is not a skill invocation in the TUI: the popup entry
    must be accepted with Enter, which attaches the skill to the message.
    """
    match = MENTION_RE.match(prompt)
    if match is None:
        tui.send_text(prompt)
        tui.send_key("Enter")
        return
    mention, rest = match.group(1), match.group(2)
    tui.send_text(mention)
    typed = False
    wait_until = time.monotonic() + 5.0
    while time.monotonic() < wait_until:
        time.sleep(POLL_SECONDS)
        if re.search(r"\bskill\b", tui.capture()):
            typed = True
            break
    if not typed:
        tui.send_text(" " + rest)
        tui.send_key("Enter")
        return
    tui.send_key("Enter")
    time.sleep(POLL_SECONDS)
    tui.send_text(rest)
    tui.send_key("Enter")


class RunError(RuntimeError):
    pass


def _stable_screen(screen: str) -> str:
    """The screen without spinner frames, so animation alone is not progress."""
    return SPINNER_RE.sub("", screen)


def _latest_mtime(root: Path) -> float:
    """Newest modification time under the workspace, 0 when it is empty."""
    newest = 0.0
    for path in root.rglob("*"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime > newest:
            newest = mtime
    return newest


@dataclass(frozen=True)
class Counts:
    texts: int
    keys: int


class Bench(Protocol):
    def done(self, workspace: Path) -> str | None:
        """Return a stop reason, or None to keep going."""

    def act(self, turn: Turn) -> Action | None:
        """Return the next action, or None to keep polling."""

    def summary(self, counts: Counts) -> dict[str, object]:
        """Extra fields for summary.json, such as approval counters."""


@dataclass
class Outcome:
    case: str
    done: bool
    reason: str
    elapsed: float
    workspace: Path
    counts: Counts
    extra: dict[str, object]
    log: list[str]


def run(
    case: Case,
    bench: Bench,
    *,
    keep: Path | None = None,
    host: Host = OPENCODE,
    prepare: Callable[[Path], None] | None = None,
    stall_seconds: float = STALL_SECONDS,
) -> Outcome:
    workspace = Path(tempfile.mkdtemp(prefix=f"sek-bench-{case.id}-"))
    if case.fixture is not None and case.fixture.is_dir():
        shutil.copytree(case.fixture, workspace, dirs_exist_ok=True)
    if prepare is not None:
        try:
            prepare(workspace)
        except Exception as exc:  # noqa: BLE001 - classify the failure
            raise PreparationError(str(exc)) from exc

    started = time.monotonic()
    deadline = started + case.budget_seconds
    recorder = Recorder()
    done = False
    reason = ""
    model_line = ""
    texts = 0
    keys = 0

    tui = Session(workspace, host)
    try:
        if not tui.ready():
            reason = "not-ready"
        else:
            model_line = tui.model_line()
            tui.wait_stable(quiet=2.0, timeout=30.0)
            _submit_prompt(tui, case.prompt)
            recorder.event(0.0, "[user] " + " ".join(case.prompt.split()))
            # On a cold start the welcome screen can swallow the Enter. A
            # submitted prompt switches the status line to the busy marker.
            for _ in range(3):
                wait_until = time.monotonic() + 5.0
                submitted = False
                while time.monotonic() < wait_until:
                    time.sleep(POLL_SECONDS)
                    if tui.interrupted(normalize(tui.capture())):
                        submitted = True
                        break
                if submitted:
                    break
                tui.send_key("Enter")

            previous = normalize(tui.capture())
            previous_stable = _stable_screen(previous)
            changed_at = time.monotonic()
            last_logged = changed_at
            active_at = changed_at
            last_file_mtime = _latest_mtime(workspace)

            while time.monotonic() < deadline:
                stop = bench.done(workspace)
                if stop:
                    done = stop == "done"
                    reason = stop
                    break
                if texts + keys >= case.max_turns:
                    reason = "turns"
                    break
                time.sleep(POLL_SECONDS)
                screen = normalize(tui.capture())
                now = time.monotonic()
                changed = screen != previous
                if changed:
                    changed_at = now
                stable = _stable_screen(screen)
                if stable != previous_stable:
                    previous_stable = stable
                    active_at = now
                newest = _latest_mtime(workspace)
                if newest > last_file_mtime:
                    last_file_mtime = newest
                    active_at = now
                if now - active_at >= stall_seconds:
                    reason = "stalled"
                    break
                action = bench.act(
                    Turn(
                        screen=screen,
                        state=tui.state(screen),
                        interrupted=tui.interrupted(screen),
                        changed=changed,
                        quiet_for=now - changed_at,
                        elapsed=now - started,
                    )
                )
                if action is not None:
                    if action.kind == "text":
                        texts += 1
                    elif action.kind in ("key", "keys"):
                        keys += 1
                    _apply(tui, recorder, action, now - started)
                if changed and now - last_logged >= 10:
                    recorder.event(now - started, screen)
                    last_logged = now
                previous = screen
            else:
                reason = "budget"

            if not done and bench.done(workspace) == "done":
                done = True
                reason = "done"
    finally:
        try:
            recorder.event(time.monotonic() - started, normalize(tui.capture()))
        except Exception:  # noqa: BLE001 - a dead tmux session still closes
            pass
        tui.close()

    elapsed = time.monotonic() - started
    counts = Counts(texts=texts, keys=keys)
    extra = bench.summary(counts)
    if keep is not None:
        recorder.write(
            keep,
            workspace,
            {
                "case": case.id,
                "model": model_line or case.model,
                "done": done,
                "reason": reason,
                **extra,
                "elapsed_seconds": round(elapsed, 1),
            },
        )

    return Outcome(
        case=case.id,
        done=done,
        reason=reason,
        elapsed=elapsed,
        workspace=workspace,
        counts=counts,
        extra=extra,
        log=recorder.entries,
    )


def _apply(
    tui: Session, recorder: Recorder, action: Action, elapsed: float
) -> None:
    if action.kind == "text":
        tui.send_text(action.value)
        tui.send_key("Enter")
        recorder.event(elapsed, f"[user] {action.value}")
        return
    if action.kind == "key":
        tui.send_key(action.value)
        note = f" ({action.note})" if action.note else ""
        recorder.event(elapsed, f"[key] {action.value}{note}")
        return
    if action.kind == "keys":
        keys = [part for part in action.value.split(",") if part]
        for key in keys:
            tui.send_key(key)
        note = f" ({action.note})" if action.note else ""
        recorder.event(elapsed, f"[key] {', '.join(keys)}{note}")
        return
    raise RunError(f"unknown action kind: {action.kind}")
