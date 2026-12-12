"""Task-definition policy for the shared harness.

Everything that names this workflow lives here: the done marker, the question
format, the approval text, and the Change Proposal cap.
"""

from __future__ import annotations

import re
from pathlib import Path

from kit.runner import Counts
from kit.turn import Action, Turn

APPROVAL = (
    'Approved. Record my exact words: "Approved, continue." '
    "If you asked me a question, take your recommended option and continue. "
    "If you proposed a Change Proposal, approve it, implement it, and rerun the "
    "affected stages."
)

STATUS_DONE = re.compile(r"^status:\s*done\s*$", re.MULTILINE)
CHANGE_PROPOSALS = ".sek/planning/*/metadata/change-proposals/CP-*.md"
ACTION_COOLDOWN = 2.0
QUESTION_RETRY = 6.0
CYCLE_CAP = 3


def question_block(screen: str) -> str:
    """Return the text under a '# Questions' header, or ''."""
    marker = "# Questions"
    index = screen.find(marker)
    if index < 0:
        return ""
    lines = [line.strip() for line in screen[index:].splitlines()[1:6]]
    return "\n".join(line for line in lines if line)


def workflow_done(workspace: Path) -> bool:
    for path in workspace.glob(".sek/planning/*/metadata/workflow.yaml"):
        if STATUS_DONE.search(path.read_text(encoding="utf-8")):
            return True
    return False


class TaskDefinitionBench:
    def __init__(self) -> None:
        self._last_action = 0.0
        self._question = ""
        self._question_at = 0.0
        self._attempts = 0

    def done(self, workspace: Path) -> str | None:
        if workflow_done(workspace):
            return "done"
        proposals = workspace.glob(CHANGE_PROPOSALS)
        if len(list(proposals)) > CYCLE_CAP:
            return "cycles"
        return None

    def act(self, turn: Turn) -> Action | None:
        now = turn.elapsed
        question = question_block(turn.screen)
        if question and turn.interrupted:
            if question != self._question:
                self._question = question
                self._question_at = now
                self._attempts = 0
            if (
                now - self._question_at >= 3
                and now - self._last_action >= QUESTION_RETRY
                and self._attempts < 2
            ):
                self._attempts += 1
                self._last_action = now
                return Action("key", "Enter", "question")
            return None

        if turn.state == "permission":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "permission")
            return None

        if turn.state == "form":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "form")
            return None

        if (
            not turn.changed
            and turn.quiet_for >= 3
            and now - self._last_action >= ACTION_COOLDOWN
        ):
            self._last_action = now
            return Action("text", APPROVAL)
        return None

    def summary(self, counts: Counts) -> dict[str, object]:
        return {
            "text_approvals": counts.texts,
            "form_keys": counts.keys,
        }
