"""Drive a real agent TUI inside a tmux session.

The harness sends keystrokes like a person and reads the rendered screen. It
does not pass flags that change agent behavior and does not write config.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from .host import OPENCODE, Host

POLL_SECONDS = 0.5
QUIET_SECONDS = 3.0


class TmuxError(RuntimeError):
    pass


def normalize(screen: str) -> str:
    return "\n".join(line.rstrip() for line in screen.splitlines()).strip("\n")


class Session:
    def __init__(
        self,
        cwd: Path,
        host: Host = OPENCODE,
        *,
        width: int = 120,
        height: int = 40,
    ) -> None:
        if shutil.which("tmux") is None:
            raise TmuxError("tmux is not installed; run: brew install tmux")
        self.host = host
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
                host.command,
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

    def ready(self, timeout: float = 60.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.host.ready in self.capture():
                return True
            time.sleep(POLL_SECONDS)
        return False

    def wait_stable(
        self, quiet: float = QUIET_SECONDS, timeout: float = 180.0
    ) -> str:
        last = ""
        changed = time.monotonic()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            time.sleep(POLL_SECONDS)
            screen = normalize(self.capture())
            if screen != last:
                last = screen
                changed = time.monotonic()
                continue
            if time.monotonic() - changed >= quiet:
                return screen
        return last

    def model_line(self) -> str:
        for line in self.capture().splitlines():
            if self.host.model in line:
                return line.strip()
        return ""

    def state(self, screen: str) -> str:
        if self.host.permission in screen:
            return "permission"
        if self.host.form in screen:
            return "form"
        return "reply"

    def interrupted(self, screen: str) -> bool:
        return self.host.interrupt in screen

    def close(self) -> None:
        subprocess.run(
            ["tmux", "kill-session", "-t", self.name],
            capture_output=True,
            text=True,
        )


def smoke(host: Host = OPENCODE, timeout: float = 180.0) -> tuple[str, str]:
    """Run one turn against a throwaway workspace.

    Returns a failure reason (empty on success) and the last screen, so the
    caller can print the screen when something goes wrong.
    """
    with tempfile.TemporaryDirectory(prefix="sek-bench-") as workspace:
        tui = Session(Path(workspace), host)
        try:
            if not tui.ready():
                return "TUI did not become ready", tui.capture()
            tui.send_text("Reply with exactly: ok")
            tui.send_key("Enter")
            screen = tui.wait_stable(timeout=timeout)
        finally:
            tui.close()
    if not any(line.strip() == "ok" for line in screen.splitlines()):
        return "no 'ok' reply", screen
    return "", screen
