from pathlib import Path

from sek.tui import app, controls
from sek.tui.state import Session


def test_confirmation_freezes_target_and_escape_cancels(tmp_path):
    session = Session(tmp_path, lambda _: {"workspaces": []})
    session.set_area("agents")
    session.agent_id = "session-1"
    assert session.run_command("handoff")
    assert session.mode == "confirm-control"
    session.agent_id = "different"
    assert session.control.target == "session-1"
    app._handle_modal_key(session, 10)
    assert session.mode == "confirm-control"
    app._handle_modal_key(session, 27)
    assert session.control is None and session.mode == "normal"


def test_closed_command_set_and_no_shell(tmp_path, monkeypatch):
    assert controls.prepare(["resume"], None) is None
    assert controls.prepare(["stop", "bad"], "a") is None
    assert controls.prepare(["delete", "--confirm"], "a") is None
    request = controls.prepare(["stop", "a"*32], "session-1")
    assert request.args == ("agents", "stop", "a"*32, "--session", "session-1")
    calls = []
    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return controls.subprocess.CompletedProcess(argv, 0, '{"state":"exit-requested"}', "")
    monkeypatch.setattr(controls.subprocess, "run", run)
    assert controls.execute(request, tmp_path) == "exit-requested"
    argv, kwargs = calls[0]
    assert argv[-1] == "--confirm" and not kwargs.get("shell")
    assert kwargs["cwd"] == tmp_path


def test_pty_cancel_does_not_launch(tmp_path):
    import os
    from test_tui_app import spawn, read_until, wait_exit, close_pty

    fake = tmp_path / "codex"
    fake.write_text("#!/bin/sh\ntouch unexpected-launch\n")
    fake.chmod(0o700)
    proc, master = spawn(tmp_path, {"PATH": str(tmp_path) + os.pathsep + os.environ["PATH"]})
    try:
        os.write(master, b":start\r")
        assert b"Confirm operation" in read_until(master, b"Confirm operation")
        os.write(master, b"\rnq")
        code, _ = wait_exit(proc, master)
        assert code == 0
        assert not (tmp_path / "unexpected-launch").exists()
        assert not list(tmp_path.rglob("run-*.json"))
    finally:
        close_pty(master)
        if proc.poll() is None:
            proc.kill()
            proc.wait()
