"""Capture what happened during a run.

The screen log keeps the `=== <seconds>s ===` blocks the grader already
parses, so a refactor does not invalidate old reports.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


class Recorder:
    def __init__(self) -> None:
        self.entries: list[str] = []

    def event(self, elapsed: float, text: str) -> None:
        self.entries.append(f"=== {elapsed:.1f}s ===\n{text}")

    def write(
        self, keep: Path, workspace: Path, summary: dict[str, object]
    ) -> None:
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "screen.log").write_text(
            "\n\n".join(self.entries) + "\n", encoding="utf-8"
        )
        staged = keep / "workspace"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(
            workspace, staged, ignore=shutil.ignore_patterns(".git")
        )
        record = dict(summary)
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        (keep / "summary.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
