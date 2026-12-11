"""Drive a real OpenCode TUI inside a tmux session.

The harness sends keystrokes like a person and reads the rendered screen.
It does not pass flags that change agent behavior and does not write config.
"""

from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path

READY = "ctrl+p commands"
FORM = "enter submit"
PERMISSION = "Permission required"


class TmuxError(RuntimeError):
    pass


class Session:
    def __init__(
        self,
        cwd: Path,
        *,
        width: int = 120,
        height: int = 40,
        command: str = "opencode",
    ) -> None:
        if shutil.which("tmux") is None:
            raise TmuxError("tmux is not installed; run: brew install tmux")
        self.name = f"sek-bench-{uuid.uuid4().hex[:8]}"
        subprocess.run(
            [
                "tmux",
                "new-session",
                "-d",
                "-s",
                self.name,
                "-x",
                str(width),
                "-y",
                str(height),
                "-c",
                str(cwd),
                command,
            ],
            check=True,
            capture_output=True,
            text=True,
        )

    def capture(self) -> str:
        completed = subprocess.run(
            ["tmux", "capture-pane", "-p", "-t", self.name],
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            raise TmuxError(completed.stderr.strip() or "capture failed")
        return completed.stdout

    def send_text(self, text: str) -> None:
        line = " ".join(text.split())
        subprocess.run(
            ["tmux", "send-keys", "-t", self.name, "-l", line],
            check=True,
            capture_output=True,
            text=True,
        )

    def send_key(self, key: str) -> None:
        subprocess.run(
            ["tmux", "send-keys", "-t", self.name, key],
            check=True,
            capture_output=True,
            text=True,
        )

    def close(self) -> None:
        subprocess.run(
            ["tmux", "kill-session", "-t", self.name],
            capture_output=True,
            text=True,
        )
