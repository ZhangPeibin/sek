import json
import os
from pathlib import Path
from shutil import copyfile
from threading import Event

from sek.runtime import observation

FIX = Path(__file__).parent / "fixtures/observations"


def source(home):
    root = home / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-shared.jsonl"
    copyfile(FIX / path.name, path)
    with path.open("a") as out:
        out.write('{"type":"event_msg","payload":{"type":"task_started","text":"PRIVATE_BODY"}}\n')
    return path


def test_restart_corruption_and_privacy(tmp_path, monkeypatch):
    path = source(tmp_path)
    first = observation.scan(tmp_path, Event())
    db = tmp_path / "Library/Application Support/sek/runtime/index.db"
    assert db.stat().st_mode & 0o777 == 0o600
    assert db.parent.stat().st_mode & 0o777 == 0o700
    assert b"PRIVATE_BODY" not in db.read_bytes()
    with monkeypatch.context() as patch:
        def fail(*args):
            raise AssertionError("unchanged log was parsed")
        patch.setattr(observation, "parse", fail)
        assert observation.scan(tmp_path, Event()) == first
    db.write_bytes(b"corrupt")
    assert observation.scan(tmp_path, Event()) == first
    path.unlink()
    assert not observation.scan(tmp_path, Event()).rows


def test_index_symlink_never_overwrites_target(tmp_path):
    source(tmp_path)
    db = tmp_path / "Library/Application Support/sek/runtime/index.db"
    db.parent.mkdir(parents=True, mode=0o700)
    outside = tmp_path / "outside"
    outside.write_bytes(b"untouched")
    db.symlink_to(outside)
    assert observation.scan(tmp_path, Event()).rows
    assert db.is_symlink() and outside.read_bytes() == b"untouched"


def test_agents_list(cli, capsys):
    source(cli.home)
    assert cli.run("agents", "list", "--json") == 0
    result = json.loads(capsys.readouterr().out)
    assert result["rows"][0]["id"] == "shared"
    assert "PRIVATE_BODY" not in str(result)


def test_live_state_rechecked_even_when_transcript_cached(tmp_path, monkeypatch):
    from sek.runtime import liveness
    path = source(tmp_path)
    monkeypatch.setattr(liveness, "_processes", lambda: {123: (100, b"codex")})
    monkeypatch.setattr(liveness, "_read", lambda *args: b"p123\0\nn" + os.fsencode(path) + b"\0")
    index = observation.SessionIndex(tmp_path)
    assert index.refresh(Event()).rows[0].state == "Busy"
    with path.open("a") as out:
        out.write('{"type":"event_msg","payload":{"type":"task_complete"}}\n')
    assert index.refresh(Event()).rows[0].state == "Idle"
    monkeypatch.setattr(liveness, "_read", lambda *args: b"")
    assert index.refresh(Event()).rows[0].state == "Unknown"
    monkeypatch.setattr(liveness, "_processes", lambda: {})
    assert index.refresh(Event()).rows[0].state == "Exited"


def test_macos_process_and_open_file(tmp_path):
    import sys
    import pytest
    from sek.runtime import liveness

    if sys.platform != "darwin":
        pytest.skip("macOS process integration")
    path = source(tmp_path)
    with path.open("rb") as source_file:
        processes = liveness._processes()
        pid = os.getpid()
        assert processes[pid][0] > 0
        holders = liveness._holders({pid})
        assert pid in holders[path.resolve()]
        assert source_file.readable()


def test_codex_window_and_alert(tmp_path):
    from sek.tui import render
    path = source(tmp_path)
    path.write_bytes(path.read_bytes().replace(b'"input_tokens":20', b'"input_tokens":82'))
    result = observation.scan(tmp_path, Event())
    assert result.rows[0].window == 100
    lines = render.view_body_lines({"observations": result}, None, area="agents")
    assert "85% critical" in render.plain_text(lines)


def test_codex_only(tmp_path, monkeypatch):
    source(tmp_path)
    original = os.walk
    visited = []
    def track(root, **kwargs):
        visited.append(root)
        return original(root, **kwargs)
    monkeypatch.setattr(os, "walk", track)
    assert observation.scan(tmp_path, Event()).rows[0].provider == "codex"
    assert visited == [tmp_path / ".codex/sessions"]


def test_codex_pid_reuse(tmp_path, monkeypatch):
    from sek.runtime import liveness
    path = source(tmp_path)
    samples = iter([{123: (100, b"codex")}, {123: (200, b"codex")}])
    monkeypatch.setattr(liveness, "_processes", lambda: next(samples))
    monkeypatch.setattr(liveness, "_holders", lambda pids: {path: pids})
    assert observation.scan(tmp_path, Event()).rows[0].state == "Unknown"
