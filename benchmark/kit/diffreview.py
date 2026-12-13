"""Policy for skills that review a diff, report findings, and fix them.

The skill names its own checks. This policy only keeps a TUI session moving
through permission and form prompts. Headless runs do not use the loop.
"""

from __future__ import annotations

from pathlib import Path

from .runner import Counts
from .turn import Action, Turn


class DiffReviewBench:
    def __init__(self) -> None:
        self._last = -100.0

    def done(self, workspace: Path) -> str | None:
        return None

    def act(self, turn: Turn) -> Action | None:
        if turn.state not in ("permission", "form"):
            return None
        if turn.elapsed - self._last < 2:
            return None
        self._last = turn.elapsed
        return Action("key", "Enter", turn.state)

    def summary(self, counts: Counts) -> dict[str, object]:
        return {"form_keys": counts.keys, "text_actions": counts.texts}
