import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


def test_no_implicit_launch(cli, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected launch")
    monkeypatch.setattr(subprocess, "run", forbidden)
    assert cli.run("agents", "start") != 0
    assert cli.run("agents", "start", "--conf") != 0
    assert cli.run("agents", "list", "--confirm") != 0


def test_source_identity_is_unique(tmp_path):
    from sek.runtime.managed import native_id

    path = tmp_path / "rollout-x.jsonl"
    meta = {"type": "session_meta", "payload": {"id": "a", "cwd": str(tmp_path)}}
    path.write_text(json.dumps(meta) + "\n")
    assert native_id(path, tmp_path) == "a"
    assert native_id(path, tmp_path.parent) is None
    with path.open("a") as out:
        meta["payload"]["id"] = "b"
        out.write(json.dumps(meta) + "\n")
    assert native_id(path, tmp_path) is None


def test_private_tmux_roundtrip(tmp_path, monkeypatch):
    from sek.runtime import managed

    if sys.platform != "darwin" or not shutil.which("tmux"):
        pytest.skip("macOS tmux integration")
    project = tmp_path / "work ' $HOME ; 中文"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    fake = tmp_path / "codex"
    fake.write_text("#!/bin/sh\npwd > ready\ntmux wait-for -S ready\nexec /bin/sleep 45\n")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    run = managed.start(home, project)
    try:
        subprocess.run(["tmux", "-L", "sek-" + run, "wait-for", "ready"], check=True, timeout=5)
        assert managed.status(home, run)["state"] == "unlinked"
        assert (project / "ready").read_text().strip() == str(project.resolve())
        assert managed.record_path(home, run).stat().st_mode & 0o777 == 0o600
    finally:
        subprocess.run(["tmux", "-L", "sek-" + run, "kill-server"], check=True)
    assert managed.status(home, run)["state"] == "review"


def test_binding_requires_unique_stable_holder(tmp_path, monkeypatch):
    from sek.runtime import managed

    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-a.jsonl"
    path.write_text(json.dumps({"type": "session_meta",
                                "payload": {"id": "a", "cwd": str(tmp_path)}}))
    before = {12: (100, b"node"), 34: (101, b"codex")}
    live = dict(before)
    holders = {path: {34}}
    monkeypatch.setattr(managed, "_descendants", lambda pid: {12, 34})
    monkeypatch.setattr(managed.liveness, "_processes", lambda: live)
    monkeypatch.setattr(managed.liveness, "_codex", lambda processes: holders)
    assert managed._binding(tmp_path, tmp_path, 12, before) == "a"
    live[34] = (200, b"codex")
    assert managed._binding(tmp_path, tmp_path, 12, before) is None
    live.update(before)
    holders[path].add(99)
    assert managed._binding(tmp_path, tmp_path, 12, before) is None
