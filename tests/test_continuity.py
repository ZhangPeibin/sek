import json
import os
from pathlib import Path
from threading import Event

import pytest

from sek.errors import SekError
from sek.runtime import managed
from sek.runtime.artifact import HEADINGS


def test_explicit_assignment(cli, monkeypatch, capsys):
    from sek import status
    monkeypatch.setattr(status, "collect", lambda project: {
        "workspaces": [{"slug": "project", "tickets": [{"id": "T1"}]}]})
    calls = []
    monkeypatch.setattr(managed, "start", lambda *a, **k: calls.append(k) or "a"*32)
    args = ("agents", "start", "--confirm", "--workspace", "project", "--role", "implementer")
    assert cli.run(*args, "--ticket", "missing") == 1
    assert not calls
    assert cli.run(*args, "--ticket", "T1") == 0
    assert calls[0]["assignment"]["ticket"] == "T1"


def test_handoff_lifecycle(tmp_path, monkeypatch):
    from sek.runtime import handoff
    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    source = root / "rollout-session.jsonl"
    source.write_text(json.dumps({"type": "session_meta", "payload": {
        "id": "session", "cwd": str(tmp_path)}}) + "\n")
    fake = tmp_path / "codex"
    content = "\n".join(h + "\nprivate-note" for h in HEADINGS)
    fake.write_text("#!/usr/bin/env python3\nimport sys,pathlib\n"
                    "assert 'read-only' in sys.argv and '--ephemeral' in sys.argv\n"
                    "sys.stdin.read()\npathlib.Path(sys.argv[sys.argv.index('-o')+1]).write_text("
                    + repr(content) + ")\n")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setattr(handoff, "holders", lambda path: set())
    monkeypatch.setattr(handoff, "spawn", lambda *args: None)
    task = handoff.create(tmp_path, "session", tmp_path)
    with pytest.raises(SekError):
        handoff.create(tmp_path, "session", tmp_path)
    handoff.work(tmp_path, task)
    assert handoff.show(tmp_path, task)["state"] == "ready"
    artifact = handoff.result(tmp_path, task)
    assert artifact.read_text() == content
    assert artifact.stat().st_mode & 0o777 == 0o600
    assert "private-note" not in (artifact.parent / "task.json").read_text()
    with pytest.raises(SekError):
        handoff.cancel(tmp_path, task)
    artifact.write_text("tampered")
    with pytest.raises(SekError):
        handoff.result(tmp_path, task)
    handoff.delete(tmp_path, task)
    assert not artifact.exists()
    task = handoff.create(tmp_path, "session", tmp_path)
    handoff.cancel(tmp_path, task)
    handoff.work(tmp_path, task)
    assert handoff.show(tmp_path, task)["state"] == "cancelled"


def test_handoff_no_unconfirmed_actions(cli, capsys):
    for action in ("create", "cancel", "delete", "retry", "continue"):
        assert cli.run("handoff", action, "not-a-task") == 1
    assert cli.run("handoff", "list") == 0
    assert json.loads(capsys.readouterr().out) == []


def test_associations_need_live_nonconflicting_evidence(tmp_path, monkeypatch):
    from sek.runtime.observation import Observation

    run = "1" * 32
    info = {"run": run, "project": str(tmp_path),
            "assignment": {"workspace": "alpha", "ticket": "T1", "role": "verifier"}}
    managed._publish(managed.record_path(tmp_path, run), info)
    row = Observation("codex", "s", "project", None, (1, 2, 3, 4), 10, 100, 0, state="Idle")
    assert not managed.associations(tmp_path, tmp_path, [row], Event())
    monkeypatch.setattr(managed, "status", lambda home, run: {"state": "linked", "session_id": "s"})
    assert managed.associations(tmp_path, tmp_path, [row], Event())[0]["ticket"] == "T1"
    managed._publish(managed.record_path(tmp_path, "2"*32), info)
    assert not managed.associations(tmp_path, tmp_path, [row], Event())


def test_detached_worker_survives_cli_exit(tmp_path):
    import subprocess
    import sys
    import time
    from sek.runtime import handoff

    home = tmp_path / "home"
    root = home / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-detached.jsonl"
    path.write_text(json.dumps({"type": "session_meta", "payload": {
        "id": "detached", "cwd": str(tmp_path)}}) + "\n")
    binary = tmp_path / "codex"
    body = "\n".join(h + "\nSynthetic work" for h in HEADINGS)
    binary.write_text("#!/usr/bin/env python3\nimport sys,pathlib\n"
                      "sys.stdin.read()\npathlib.Path(sys.argv[sys.argv.index('-o')+1]).write_text("
                      + repr(body) + ")\n")
    binary.chmod(0o700)
    env = dict(os.environ, HOME=str(home), PATH=str(tmp_path) + os.pathsep + os.environ["PATH"],
               PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    proc = subprocess.run([sys.executable, "-m", "sek", "handoff", "create", "detached", "--confirm"],
                          cwd=tmp_path, env=env, capture_output=True, timeout=10, check=True)
    task = json.loads(proc.stdout)["task"]
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        data = handoff.show(home, task)
        if data["state"] not in handoff.ACTIVE:
            break
        Event().wait(0.1)
    assert data["state"] == "ready"
    assert handoff.result(home, task).read_text() == body


def test_reconcile_never_automatically_retries(tmp_path, monkeypatch):
    from sek.runtime import handoff
    task = "c" * 32
    handoff.folder(tmp_path, task).mkdir(mode=0o700)
    data = dict(task=task, session="x", source="x", project="y", created=0,
                state="interrupted", worker=42, generation_requested=True, provider_pid=44)
    handoff._save(tmp_path, data)
    monkeypatch.setattr(handoff.liveness, "_processes", lambda: {44: (1, b"codex")})
    with pytest.raises(SekError):
        handoff.reconcile(tmp_path, task)
    monkeypatch.setattr(handoff.liveness, "_processes", lambda: {})
    assert handoff.reconcile(tmp_path, task)["state"] == "failed"
    assert handoff._ids(tmp_path) == [task]


def test_scoped_usage_and_exact_cost(tmp_path):
    from sek.runtime.observation import parse
    path = tmp_path / "rollout-test.jsonl"
    fixture = Path(__file__).parent / "fixtures/observations/rollout-shared.jsonl"
    text = fixture.read_text().replace("test-a", "gpt-5.5").replace("test-b", "gpt-5.5")
    path.write_text(text)
    row = parse(path, "codex", Event())
    assert row.lifetime_usd == pytest.approx((27*5+7*30+5*0.5)/1e6)
    run = parse(path, "codex", Event(), since=1767225605)
    assert run.run_usage == (17, 3, 3, 0)
    assert run.run_usd == pytest.approx((17*5+3*30+3*0.5)/1e6)
    path.write_text(text.replace("gpt-5.5", "gpt-5.5-custom"))
    assert parse(path, "codex", Event()).lifetime_usd is None


def test_stop_only_exact_idle_run(tmp_path, monkeypatch):
    import signal
    run = "d" * 32
    path = tmp_path / "rollout-shared.jsonl"
    fixture = Path(__file__).parent / "fixtures/observations/rollout-shared.jsonl"
    path.write_bytes(fixture.read_bytes())
    managed._publish(managed.record_path(tmp_path, run), {"pid": 10, "started": 90})
    monkeypatch.setattr(managed, "status", lambda *args: {"state": "linked", "session_id": "shared"})
    monkeypatch.setattr(managed, "_descendants", lambda pid: {10, 11})
    monkeypatch.setattr(managed.liveness, "_processes", lambda: {10: (90, b"node"), 11: (99, b"codex")})
    monkeypatch.setattr(managed.liveness, "_codex", lambda snapshot: {path: {11}})
    calls = []
    monkeypatch.setattr(os, "kill", lambda *args: calls.append(args))
    for kind in ("task_started", "task_complete"):
        with path.open("a") as out:
            out.write(json.dumps({"type": "event_msg", "payload": {"type": kind}}) + "\n")
        if kind == "task_started":
            with pytest.raises(SekError):
                managed.request_exit(tmp_path, run, "shared")
    with pytest.raises(SekError):
        managed.request_exit(tmp_path, run, "different")
    assert calls == []
    assert managed.request_exit(tmp_path, run, "shared")["state"] == "exit-requested"
    assert calls == [(11, signal.SIGTERM)]


def test_agent_navigation_preserves_identity(tmp_path):
    from sek.runtime.observation import Observation, Snapshot
    from sek.tui.state import Session

    session = Session(tmp_path, lambda p: {"workspaces": [{"slug": "alpha"}]})
    session.set_area("agents")
    a, b = [Observation("codex", key, "p", None, (0, 0, 0, 0), 0, None, 0) for key in ("a", "b")]
    session.observe_agents(Snapshot((a, b), False))
    session.move_vertical(1)
    session.open_selection()
    session.observe_agents(Snapshot((b, a), False))
    assert session.agent_detail and session.agent_id == "b"
    links = [{"workspace": "alpha", "session": "b"}]
    session.follow_agent(links)
    assert session.active_area == "flow" and session.selected_slug == "alpha"
    session.follow_agent(links)
    assert session.active_area == "agents" and session.agent_id == "b"


def test_handoff_assignment_and_project_timeline(tmp_path, monkeypatch):
    import hashlib
    from sek.runtime import handoff
    from sek.tui import render

    run = "a"*32
    assignment = {"workspace": "alpha", "ticket": "T01", "role": "verifier"}
    managed._publish(managed.record_path(tmp_path, run),
                     {"project": str(tmp_path), "assignment": assignment})
    monkeypatch.setattr(handoff, "source_for", lambda *args: tmp_path / "source")
    monkeypatch.setattr(handoff, "spawn", lambda *args: None)
    monkeypatch.setattr(managed, "status", lambda *args: {"state": "linked", "session_id": "s"})
    with pytest.raises(SekError):
        handoff.create(tmp_path, "other", tmp_path, run=run)
    task = handoff.create(tmp_path, "s", tmp_path, run=run)
    assert handoff.timeline(tmp_path, tmp_path.parent) == ()
    rows = handoff.timeline(tmp_path, tmp_path)
    text = render.plain_text(render.view_body_lines({"handoffs": rows}, None, area="timeline"))
    assert task in text and "queued" in text
    data = handoff.show(tmp_path, task)
    path = handoff.folder(tmp_path, task) / "handoff.md"
    path.write_text("\n".join(h + "\nSynthetic" for h in HEADINGS))
    path.chmod(0o600)
    data.update(state="ready", digest=hashlib.sha256(path.read_bytes()).hexdigest())
    handoff._save(tmp_path, data)
    with monkeypatch.context() as patch:
        patch.setattr(managed.shutil, "which", lambda name: None)
        with pytest.raises(SekError):
            handoff.continue_task(tmp_path, task)
    assert not handoff.show(tmp_path, task).get("launch_requested")
    calls = []
    monkeypatch.setattr(managed, "start", lambda *args, **kw: calls.append(kw) or "b"*32)
    assert handoff.continue_task(tmp_path, task)["run"] == "b"*32
    assert calls[0]["assignment"] == assignment
    with pytest.raises(SekError):
        handoff.continue_task(tmp_path, task)
    assert len(calls) == 1


def test_wrong_project_cannot_delete(cli, tmp_path):
    from sek.runtime import handoff
    task = "e"*32
    root = handoff.folder(cli.home, task)
    root.mkdir(mode=0o700)
    handoff._save(cli.home, dict(task=task, state="failed", session="s", created=1,
                                 source="log", project=str(tmp_path)))
    assert cli.run("handoff", "delete", task, "--confirm") == 1
    assert root.is_dir()


def test_wait_does_not_follow_replaced_source(tmp_path, monkeypatch):
    from sek.runtime import handoff
    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    source = root / "rollout-test.jsonl"
    def replace(session):
        source.write_text(json.dumps({"type": "session_meta",
                                      "payload": {"id": session, "cwd": str(tmp_path)}}))
    replace("first")
    monkeypatch.setattr(handoff, "spawn", lambda *args: None)
    monkeypatch.setattr(handoff.liveness, "_processes", lambda: {os.getpid(): (1, b"python")})
    task = handoff.create(tmp_path, "first", tmp_path)
    monkeypatch.setattr(handoff, "holders", lambda path: {1} if "first" in path.read_text() else set())
    monkeypatch.setattr(handoff.time, "sleep", lambda _: replace("second"))
    monkeypatch.setattr(handoff, "_generate", lambda *args: pytest.fail("wrong source"))
    handoff.work(tmp_path, task)
    assert handoff.show(tmp_path, task)["state"] == "failed"
