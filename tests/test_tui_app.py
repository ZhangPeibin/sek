from __future__ import annotations

import fcntl
import json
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

from test_plan_it_checks import build_workspace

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
    project: Path,
    extra_env: dict[str, str] | None = None,
    *,
    rows: int = 30,
    cols: int = 100,
) -> tuple[subprocess.Popen[bytes], int]:
    master, slave = pty.openpty()
    set_size(master, rows, cols)
    env = dict(os.environ)
    env["TERM"] = "xterm-256color"
    home = project / ".ptytest-home"
    home.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home)
    env.pop("SEK_TUI_THEME", None)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["SEK_PLAN_IT_SCRIPTS"] = str(
        ROOT / "skills" / "plan-it" / "scripts"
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
        data = read_until(master, "项目动态".encode())
        assert "项目动态".encode() in data
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_shows_explicit_project_context(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    brief = tmp_path / ".sek/planning/login/requirement-brief.md"
    with brief.open("a", encoding="utf-8") as stream:
        stream.write("\n## Project Goal\nSafe payments\n## Project Version\nv2.1\n")
    proc, master = spawn(tmp_path, rows=24, cols=100)
    try:
        data = read_until(master, "项目动态".encode())
        assert b"Safe payments" in data
        assert b"v2.1" in data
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
    proc, master = spawn(project, extra_env={"SEK_PLAN_IT_SCRIPTS": str(scripts)})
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
    proc, master = spawn(tmp_path, rows=110, cols=140)
    try:
        dashboard_footer = "选择".encode()
        initial = read_until(master, b"PgDn")
        assert dashboard_footer in initial
        assert b"Tab" in initial
        assert "工单耗时".encode() in initial
        # Enter focuses tickets while retaining the Dashboard as Flow's return view.
        os.write(master, b"\r")
        drain(master, timeout=0.2)
        os.write(master, b"g")
        flow_output = read_until(master, b"g back")
        assert b"Flow" in flow_output
        assert b"g back" in flow_output
        drain(master)
        os.write(master, b"r")
        drain(master, timeout=0.5)
        os.write(master, b"g")
        back = read_until(master, dashboard_footer)
        assert dashboard_footer in back
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_g_toggles_flow_from_plan_and_restores(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        dashboard_footer = "选择".encode()
        assert dashboard_footer in read_until(master, dashboard_footer)
        os.write(master, b"3")
        plan = read_until(master, "Plan · j/k workspace".encode("utf-8"))
        assert b"Stages" in plan
        drain(master, timeout=0.2)
        os.write(master, b"g")
        flow = read_until(master, b"Level")
        assert b"Flow" in flow
        assert b"Level" in flow
        os.write(master, b"\r")
        drain(master, timeout=0.2)
        os.write(master, b"g")
        back = read_until(master, b"Features")
        assert b"Features" in back
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_area_focus_keys_and_enter_from_run(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path)
    try:
        dashboard_footer = "选择".encode()
        assert dashboard_footer in read_until(master, dashboard_footer)
        os.write(master, b"2")
        run = read_until(master, b"h/l lane")
        assert b"h/l lane" in run
        assert b"In Progress" in run
        for key in (b"l", b"j", b"k", b"h"):
            os.write(master, key)
            drain(master, timeout=0.15)
        assert proc.poll() is None
        os.write(master, b"\r")
        plan = read_until(master, "Plan · j/k workspace".encode("utf-8"))
        assert "Plan · j/k workspace".encode("utf-8") in plan
        drain(master)
        os.write(master, b"\t")
        timeline = read_until(master, "Timeline · j/k workspace".encode("utf-8"))
        assert "Timeline · j/k workspace".encode("utf-8") in timeline
        drain(master)
        os.write(master, b"\t")
        agents = read_until(master, b"Agents ")
        assert b"Agents " in agents
        drain(master)
        os.write(master, b"\t")
        portfolio = read_until(master, "Portfolio · j/k workspace".encode("utf-8"))
        assert "Portfolio · j/k workspace".encode("utf-8") in portfolio
        drain(master)
        os.write(master, b"\t")
        run_again = read_until(master, b"h/l lane")
        assert b"h/l lane" in run_again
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
        initial = read_until(master, "▸ Second workspace".encode())
        assert "▸ Second workspace".encode() in initial
        os.write(master, b"j")
        moved = read_until(master, "▸ Password login".encode())
        assert "▸ Password login".encode() in moved
        os.write(master, b"g")
        graph = read_until(master, b"g back")
        assert b"Flow" in graph
        assert b"g back" in graph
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
        assert "项目动态".encode() in read_until(master, "项目动态".encode())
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
        assert 'theme = "tokyo_night_day"' in config_file.read_text(encoding="utf-8")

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
    proc, master = spawn(tmp_path, rows=110, cols=140)
    try:
        output = read_until(master, b"PgDn")
        assert "工单验证 1/1".encode() in output
        assert "已验证".encode() in output
        os.write(master, b"3")
        plan = read_until(master, b"1/1 verified")
        assert b"1/1 verified" in plan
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


def test_pty_auto_refreshes_active_work_and_manual_refresh_when_idle(
    tmp_path: Path,
) -> None:
    workspace = build_workspace(tmp_path)
    state_path = workspace / "metadata" / "implementation.json"

    def write_state(status: str, ticket_status: str) -> None:
        state_path.write_text(
            '{"schema": 1, "status": "%s", "tickets": {"T001": '
            '{"status": "%s", "attempts": 1}}}' % (status, ticket_status),
            encoding="utf-8",
        )

    write_state("in-progress", "in-progress")
    proc, master = spawn(tmp_path, rows=110, cols=140)
    try:
        initial = read_until(master, b"PgDn")
        assert b"PgDn" in initial
        assert "实施中".encode() in initial

        write_state("in-progress", "verifying")
        # Curses can reuse the trailing 中 shared by 实施中 and 验证中.
        elapsed = read_until(master, "验证".encode(), timeout=6.0)
        assert "验证".encode() in elapsed

        write_state("completed", "verified")
        completed = read_until(master, "已验证".encode(), timeout=6.0)
        assert "已验证".encode() in completed
        drain(master, timeout=0.5)

        write_state("completed", "failed")
        while_idle = drain(master, timeout=2.6)
        assert "失败".encode() not in while_idle
        assert proc.poll() is None

        os.write(master, b"r")
        manual = read_until(master, "失败".encode(), timeout=4.0)
        assert "失败".encode() in manual
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_timeline_events_filter_and_enter_to_plan(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    state_path = workspace / "metadata" / "implementation.json"
    state_path.write_text(
        json.dumps(
            {
                "schema": 1,
                "status": "completed",
                "tickets": {
                    "T001": {
                        "status": "verified",
                        "attempts": 1,
                        "commit": "abc123",
                    }
                },
                "events": [
                    {
                        "type": "workspace_start",
                        "timestamp": "2026-12-22T10:00:00Z",
                    },
                    {
                        "type": "ticket_start",
                        "timestamp": "2026-12-22T10:01:00Z",
                        "ticket": "T001",
                    },
                    {
                        "type": "verification_pass",
                        "timestamp": "2026-12-22T10:05:00Z",
                        "ticket": "T001",
                        "commit": "abc123",
                        "note": "timeline-detail",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    proc, master = spawn(tmp_path)
    try:
        assert "项目动态".encode() in read_until(master, "项目动态".encode())
        os.write(master, b"4")
        timeline = read_until(master, "Timeline · j/k workspace".encode("utf-8"))
        assert "Timeline · j/k workspace".encode("utf-8") in timeline
        assert b"timeline-detail" in timeline
        assert b"abc123" in timeline
        os.write(master, b"/")
        assert b"Filter:" in read_until(master, b"Filter:")
        os.write(master, b"nope\r")
        empty = read_until(master, b"No execution events recorded.")
        assert b"No execution events recorded." in empty
        os.write(master, b"\x1b")
        restored = read_until(master, b"timeline-detail")
        assert b"timeline-detail" in restored
        os.write(master, b"\r")
        plan = read_until(master, "Plan · j/k workspace".encode("utf-8"))
        assert "Plan · j/k workspace".encode("utf-8") in plan
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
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
        no_matches = "无匹配工作区".encode()
        filtered = read_until(master, no_matches)
        assert no_matches in filtered
        assert b"No planning workspaces" not in filtered
        os.write(master, b"\x1b")
        assert b"login" in read_until(master, b"login")
        os.write(master, b":board\r")
        notice = read_until(master, b"unknown command: board")
        assert b"unknown command: board" in notice
        os.write(master, b":kanban\r")
        kanban_notice = read_until(master, b"unknown command: kanban")
        assert b"unknown command: kanban" in kanban_notice
        os.write(master, b":plan\r")
        assert "Plan · j/k workspace".encode("utf-8") in read_until(
            master, "Plan · j/k workspace".encode("utf-8")
        )
        os.write(master, b":timeline\r")
        assert "Timeline · j/k workspace".encode("utf-8") in read_until(
            master, "Timeline · j/k workspace".encode("utf-8")
        )
        os.write(master, b":theme catppuccin_mocha\r")
        drain(master)
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_dashboard_tab_focus_and_ticket_selection(tmp_path: Path) -> None:
    workspace_path = build_workspace(tmp_path)
    original = (workspace_path / "tickets/T001-login.md").read_text(encoding="utf-8")
    second = original.replace(
        "# T001: Password login", "# T002: Second ticket", 1
    ).replace(
        "Email and password sign-in.", "Second ticket scope.", 1
    )
    (workspace_path / "tickets/T002-second.md").write_text(second, encoding="utf-8")
    proc, master = spawn(tmp_path, rows=110, cols=140)
    try:
        initial = read_until(master, b"PgDn")
        assert "工单耗时".encode() in initial
        assert b"Password login" in initial
        os.write(master, b"\t")
        drain(master, timeout=0.3)
        os.write(master, b"j")
        moved = read_until(master, b"Second ticket")
        assert b"Second ticket" in moved
        os.write(master, b"s")
        assert "编号↑".encode() in read_until(master, "编号↑".encode())
        os.write(master, b"\r")
        assert b".sek/planning/login/" in read_until(master, b".sek/planning/login/")
        os.write(master, b"\x1b")
        assert b"Second ticket" in read_until(master, b"Second ticket")
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_dashboard_expanded_flow_view(tmp_path: Path) -> None:
    build_workspace(tmp_path)
    proc, master = spawn(tmp_path, rows=110, cols=140)
    try:
        initial = read_until(master, b"PgDn")
        assert b"PgDn" in initial
        os.write(master, b"\x1b[6~")
        initial = read_until(master, b"q quit")
        for heading in (
            b"Requirement",
            b"Code Plan",
            b"Specs",
            b"Tickets",
            b"Final Check",
            b"Implement",
            b"Verify",
        ):
            assert heading in initial
        assert b"TICKETS" in initial
        assert b"PgUp/PgDn scroll" in initial
        os.write(master, b"\x1b[5~")
        assert "工单耗时".encode() in read_until(master, "工单耗时".encode())
        os.write(master, b"q")
        code, _ = wait_exit(proc, master)
        assert code == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()


def test_pty_home_returns_to_dashboard_blocker(tmp_path: Path) -> None:
    login = build_workspace(tmp_path)
    blocked = login.parent / "blocked"
    blocked.mkdir()
    (blocked / "requirement-brief.md").write_text(
        "# Missing workflow\n\n## Business Goal\n\nRestore checkout\n", encoding="utf-8"
    )
    proc, master = spawn(tmp_path, rows=18, cols=100)
    try:
        assert b"Restore checkout" in read_until(master, b"q quit")
        os.write(master, b"\x1bOB")
        assert b"Users can sign in" in read_until(master, b"Users can sign in")
        os.write(master, b"\x1bOH")
        assert b"Restore checkout" in read_until(master, b"Restore checkout")
        os.write(master, b"q")
        assert wait_exit(proc, master)[0] == 0
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()
