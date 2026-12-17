"""Terminal UI for planning status."""

from __future__ import annotations

import sys
from pathlib import Path


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def launch(project: Path) -> int:
    from .app import run

    return run(project)
