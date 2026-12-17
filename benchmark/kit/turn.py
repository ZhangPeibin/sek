"""Data the benchmark policy sees and returns for one poll."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    screen: str        # normalized screen, trailing spaces removed
    state: str         # "reply", "form", or "permission"
    interrupted: bool  # the interrupt hint is on screen
    changed: bool      # differs from the previous capture
    quiet_for: float   # seconds since the screen last changed
    elapsed: float     # seconds since the run started


@dataclass(frozen=True)
class Action:
    kind: str         # "text", "key", or "keys" (comma-separated key names)
    value: str
    note: str = ""    # written to screen.log, e.g. "question"
