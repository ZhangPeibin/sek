from __future__ import annotations

import fcntl
import os
import pty
import select
import shutil
import signal
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

import pytest

from test_task_definition_checks import build_workspace

ROOT = Path(__file__).resolve().parents[1]
pytestmark = [
    pytest.mark.skipif(os.name != "posix", reason="pty is POSIX"),
    pytest.mark.integration,
]


def set_size(fd: int, rows: int, cols: int) -> None:
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def _become_session_leader() -> None:
    os.setsid()
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)


def spawn(
    project: Path, extra_env: dict[str, str] | None = None
) -> tuple[subprocess.Popen[bytes], int]:
    master, slave = pty.openpty()
    set_size(master, 30, 100)
    env = dict(os.environ)
    env["TERM"] = "xterm-256color"
    home = project / ".ptytest-home"
    home.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home)
    env.pop("SEK_TUI_THEME", None)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["SEK_TASK_DEFINITION_SCRIPTS"] = str(
        ROOT / "skills" / "task-definition" / "scripts"
    )
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen(
        [sys.executable, "-c", "from sek.cli import main; raise SystemExit(main())"],
        cwd=project,
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        preexec_fn=_become_session_leader,
    )
    os.close(slave)
    return proc, master


def read_until(master: int, needle: bytes, timeout: float = 8.0) -> bytes:
    data = b""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ready, _, _ = select.select([master], [], [], 0.1)
        if not ready:
            continue
        try:
            chunk = os.read(master, 8192)
        except OSError:
            break
        if not chunk:
            break
        data += chunk
        if needle in data:
            break
    return data


def wait_exit(proc: subprocess.Popen[bytes], master: int, timeout: float = 8.0) -> tuple[int, bytes]:
    data = b""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        ready, _, _ = select.select([master], [], [], 0.1)
        if ready:
            try:
                chunk = os.read(master, 8192)
            except OSError:
                chunk = b""
            if chunk:
                data += chunk
    code = proc.wait(timeout=2)
    return code, data


def close_pty(master: int | None) -> None:
    if master is None:
        return
    try:
        os.close(master)
    except OSError:
        # The pseudo-terminal may already be closed by a failed spawn.
        pass


def test_pty_opens_tui_and_exits_with_q(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        data = read_until(master, b"Workspaces")
        assert b"Workspaces" in data
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_ctrl_c_exits_cleanly(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        assert b"login" in read_until(master, b"login")
        os.write(master, b"\x03")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_missing_status_script_shows_error_and_stays_open(tmp_path: Path) -> None:
    project = tmp_path / "project"
    (project / ".sek" / "planning" / "demo").mkdir(parents=True)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    proc, master = spawn(project, extra_env={"SEK_TASK_DEFINITION_SCRIPTS": str(scripts)})
    try:
        data = read_until(master, b"Status error")
        assert b"Status error" in data
        assert b"not installed" in data
        assert proc.poll() is None
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_resize_redraws_without_exiting(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        initial = read_until(master, b"login")
        assert b"login" in initial
        set_size(master, 12, 48)
        os.kill(proc.pid, signal.SIGWINCH)
        resized = read_until(master, b"Stages", timeout=4.0)
        assert resized
        assert proc.poll() is None
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def drain(master: int, timeout: float = 0.3) -> bytes:
    data = b""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ready, _, _ = select.select([master], [], [], 0.05)
        if not ready:
            continue
        try:
            chunk = os.read(master, 8192)
        except OSError:
            break
        if not chunk:
            break
        data += chunk
    return data


def test_pty_g_toggles_flow_focus_and_refresh_keeps_it(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        assert b"Workspaces" in read_until(master, b"Workspaces")
        os.write(master, b"g")
        flow_output = read_until(master, b"Flow")
        assert b"Flow" in flow_output
        if b"g workspaces" not in flow_output:
            flow_output += read_until(master, b"g workspaces", timeout=3.0)
        assert b"g workspaces" in flow_output
        drain(master)
        os.write(master, b"r")
        drain(master, timeout=0.5)
        os.write(master, b"g")
        assert b"Features" in read_until(master, b"Features")
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_area_focus_keys_and_enter_from_board(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        assert b"Workspaces" in read_until(master, b"Workspaces")
        os.write(master, b"2")
        board = read_until(master, b"h/l column")
        assert b"h/l column" in board
        os.write(master, b"\r")
        workspaces = read_until(master, b"g flow")
        assert b"g flow" in workspaces
        drain(master)
        os.write(master, b"\t")
        board = read_until(master, b"h/l column")
        assert b"h/l column" in board
        drain(master)
        os.write(master, b"\t")
        timeline = read_until(master, b"j/k workspace")
        assert b"j/k workspace" in timeline
        drain(master)
        os.write(master, b"\t")
        drain(master)
        assert proc.poll() is None
        os.write(master, b"\t")
        wrapped = read_until(master, b"g flow")
        assert b"g flow" in wrapped
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_selection_moves_between_groups_and_graph_toggles(tmp_path: Path) -> None:
    workspace_path = build_workspace(tmp_path)
    second = workspace_path.parent / "second"
    shutil.copytree(workspace_path, second)
    brief = second / "requirement-brief.md"
    text = brief.read_text(encoding="utf-8")
    brief.write_text(
        text.replace("Password login", "Second workspace", 1),
        encoding="utf-8",
    )
    proc, master = spawn(tmp_path)
    try:
        initial = read_until(master, b"Second workspace")
        assert b"Second workspace" in initial
        os.write(master, b"j")
        moved = read_until(master, b"Password login")
        assert b"Password login" in moved
        os.write(master, b"g")
        graph = read_until(master, b"g workspaces")
        assert b"Flow" in graph
        assert b"g workspaces" in graph
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_theme_selector_preview_apply_cancel_and_save(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    home = tmp_path / ".ptytest-home"
    config_file = home / ".sek" / "config.toml"
    proc, master = spawn(tmp_path)
    try:
        assert b"Workspaces" in read_until(master, b"Workspaces")
        os.write(master, b":themes\r")
        assert b"Themes" in read_until(master, b"Themes")
        os.write(master, b"q")
        for key in (b"j", b"1", b"/", b":", b"r", b"?"):
            os.write(master, key)
        drain(master, timeout=0.3)
        assert proc.poll() is None
        os.write(master, b"\x1b")
        drain(master, timeout=0.5)
        assert not config_file.exists()

        os.write(master, b":theme\r")
        assert b"Themes" in read_until(master, b"Themes")
        os.write(master, b"\x1bOB")
        drain(master, timeout=0.2)
        os.write(master, b"\r")
        drain(master, timeout=0.5)
        assert 'theme = "tokyo_night"' in config_file.read_text(encoding="utf-8")

        os.write(master, b":theme dracula\r")
        drain(master, timeout=0.5)
        assert 'theme = "dracula"' in config_file.read_text(encoding="utf-8")
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_renders_implementation_progress_and_ticket_phase(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    state_path = workspace / "metadata" / "implementation.json"
    state_path.write_text(
        '{"schema": 1, "status": "in-progress", "tickets": {"T001": {"status": "verified", "attempts": 0}}}',
        encoding="utf-8",
    )
    proc, master = spawn(tmp_path)
    try:
        output = read_until(master, b"1/1 verified")
        assert b"1/1 verified" in output
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_closing_terminal_ends_process(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        assert b"login" in read_until(master, b"login")
        os.close(master)
        master = None
        assert proc.wait(timeout=8) is not None
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_help_filter_and_command_palette(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        assert b"login" in read_until(master, b"login")
        os.write(master, b"?")
        assert b"Shortcuts" in read_until(master, b"Shortcuts")
        os.write(master, b"\x1b")
        drain(master)
        os.write(master, b"/")
        assert b"Filter:" in read_until(master, b"Filter:")
        os.write(master, b"nope\r")
        assert b"No planning workspaces" in read_until(
            master, b"No planning workspaces"
        )
        os.write(master, b"\x1b")
        assert b"login" in read_until(master, b"login")
        os.write(master, b":board\r")
        assert b"Board" in read_until(master, b"Board")
        os.write(master, b":theme catppuccin_mocha\r")
        drain(master)
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()
