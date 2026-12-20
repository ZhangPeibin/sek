from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmark"))

import benchmark.__main__ as cli  # noqa: E402
import kit.runner as runner  # noqa: E402
from kit.case import Case  # noqa: E402
from kit.diffreview import DiffReviewBench  # noqa: E402
from kit.errors import PreparationError  # noqa: E402
from kit.headless import run as run_headless  # noqa: E402
from kit.plugin import Plugin, activate_skill, skill_marker  # noqa: E402
from kit.scratch import create as create_scratch  # noqa: E402


def _fake_opencode(tmp_path: Path, monkeypatch, body: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "opencode"
    script.write_text("#!/bin/sh\n" + body + "\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return bin_dir


def _case(budget: int = 5) -> Case:
    return Case(
        id="one",
        prompt="do it",
        fixture=None,
        model=None,
        max_turns=1,
        budget_seconds=budget,
        runs=1,
        arm="on",
        load="auto",
        adapter="headless",
        repo=None,
    )


def _plugin(tmp_path: Path, prepare=None) -> Plugin:
    return Plugin(
        id="verify-timeouts",
        skill="verify-timeouts",
        cases=tmp_path,
        make_bench=lambda case: DiffReviewBench(),
        grade=lambda case_dir, workspace, report: {
            "case": "one",
            "required": True,
            "graders": [],
        },
        adapter="headless",
        prepare=prepare,
    )


def test_headless_nonzero_exit_is_not_done(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "exit 7")
    outcome = run_headless(_case(), _plugin(tmp_path))
    assert outcome.returncode == 7
    assert outcome.reason == "error"


def test_headless_timeout_is_budget(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "sleep 5")
    outcome = run_headless(_case(budget=1), _plugin(tmp_path))
    assert outcome.returncode == 124
    assert outcome.reason == "budget"


def test_headless_missing_binary_is_not_ready(tmp_path, monkeypatch) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    outcome = run_headless(_case(), _plugin(tmp_path))
    assert outcome.returncode == 127
    assert outcome.reason == "not-ready"


class _SilentBench:
    def done(self, workspace):
        return None

    def act(self, turn):
        return None

    def summary(self, counts):
        return {}


class _StaticSession:
    def __init__(self, workspace, host):
        self.workspace = workspace

    def ready(self):
        return True

    def model_line(self):
        return "Build · test"

    def send_text(self, text):
        pass

    def send_key(self, key):
        pass

    def capture(self):
        return "Build · test\nctrl+p commands"

    def wait_stable(self, quiet=3.0, timeout=180.0):
        return self.capture()

    def state(self, screen):
        return "reply"

    def interrupted(self, screen):
        return True

    def close(self):
        pass


class _SpinnerSession(_StaticSession):
    frame = 0

    def capture(self):
        frames = "⠋⠙⠹⠸⠼⠴⠦⠧"
        char = frames[_SpinnerSession.frame % len(frames)]
        _SpinnerSession.frame += 1
        return f"{char} Build · test\nctrl+p commands"


class _MentionSession(_StaticSession):
    texts: list[str] = []
    keys: list[str] = []

    def __init__(self, workspace, host):
        super().__init__(workspace, host)
        self.texts = []
        self.keys = []
        self.mention = False

    def send_text(self, text):
        self.texts.append(text)
        if text.startswith("@"):
            self.mention = True

    def send_key(self, key):
        self.keys.append(key)

    def capture(self):
        if self.mention:
            return "skill task-definition\nBuild · test\nctrl+p commands"
        return "Build · test\nctrl+p commands"


def test_leading_skill_mention_is_accepted_from_the_popup(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "Session", _MentionSession)
    case = replace(_case(budget=5), prompt="@task-definition plan it")
    captured = []
    original = runner.Session

    def factory(workspace, host):
        session = original(workspace, host)
        captured.append(session)
        return session

    monkeypatch.setattr(runner, "Session", factory)
    outcome = runner.run(case, _SilentBench(), stall_seconds=0.3)
    assert outcome.reason == "stalled"
    session = captured[0]
    assert session.texts == ["@task-definition", "plan it"]
    assert session.keys == ["Enter", "Enter"]


def test_spinner_animation_alone_does_not_prevent_stall(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "Session", _SpinnerSession)
    outcome = runner.run(
        _case(budget=5), _SilentBench(), stall_seconds=0.3
    )
    assert outcome.reason == "stalled"


def test_quiet_screen_ends_as_stalled(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "Session", _StaticSession)
    outcome = runner.run(
        _case(budget=5), _SilentBench(), stall_seconds=0.3
    )
    assert outcome.reason == "stalled"
    assert outcome.done is False


def test_prepare_error_is_classified(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "echo ok")

    def prepare(workspace):
        raise RuntimeError("boom")

    with pytest.raises(PreparationError):
        run_headless(_case(), _plugin(tmp_path), prepare=prepare)


def _case_dir(tmp_path: Path) -> Path:
    case_dir = tmp_path / "cases" / "one"
    case_dir.mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "id": "one",
                "prompt": "prompt.md",
                "max_turns": 1,
                "budget_seconds": 5,
                "runs": 1,
            }
        )
    )
    (case_dir / "prompt.md").write_text("do it")
    return case_dir


def test_execute_records_prepare_failure(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "echo ok")
    case_dir = _case_dir(tmp_path)
    keep = tmp_path / "report"

    def prepare(workspace, case, arm):
        raise RuntimeError("boom")

    result = cli.execute(
        _plugin(tmp_path, prepare=prepare),
        case_dir,
        arm="on",
        keep=keep,
        runs=1,
    )

    summary = json.loads((keep / "summary.json").read_text())
    assert summary["arms"]["on"]["results"][0]["reason"] == "prepare"
    assert result["reason"] == ["prepare"]


def test_execute_arm_both_records_delta(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "echo ok")
    case_dir = _case_dir(tmp_path)
    keep = tmp_path / "report"

    result = cli.execute(
        _plugin(tmp_path),
        case_dir,
        arm="both",
        keep=keep,
        runs=1,
    )

    assert set(result["arms"]) == {"on", "off"}
    assert result["delta"] == 0.0
    assert result["gate"] is True
    assert result["threshold"] == 1.0
    assert (keep / "on" / "run-1" / "grade.json").is_file()
    assert (keep / "off" / "run-1" / "grade.json").is_file()


def test_threshold_can_accept_a_partial_pass(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "echo ok")
    case_dir = _case_dir(tmp_path)
    keep = tmp_path / "report"
    plugin = Plugin(
        id="verify-timeouts",
        skill="verify-timeouts",
        cases=tmp_path,
        make_bench=lambda case: DiffReviewBench(),
        grade=lambda case_dir, workspace, report: {
            "case": "one",
            "required": False,
            "graders": [
                {
                    "name": "x",
                    "required": True,
                    "passed": False,
                    "evidence": "",
                }
            ],
        },
        adapter="headless",
        prepare=None,
    )

    result = cli.execute(
        plugin, case_dir, arm="on", keep=keep, runs=1, threshold=0.0
    )

    assert result["required"] is False
    assert result["gate"] is True


def test_execute_arm_off_uses_off_as_gate(tmp_path, monkeypatch) -> None:
    _fake_opencode(tmp_path, monkeypatch, "echo ok")
    case_dir = _case_dir(tmp_path)
    keep = tmp_path / "report"

    result = cli.execute(
        _plugin(tmp_path), case_dir, arm="off", keep=keep, runs=1
    )

    assert result["required"] is True
    assert result["delta"] is None
    assert set(result["arms"]) == {"off"}


def test_activate_skill_marks_and_sandboxes(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    activate_skill(workspace, "verify-timeouts", "on")
    skill_file = (
        workspace
        / ".opencode"
        / "skills"
        / "verify-timeouts"
        / "SKILL.md"
    )
    assert skill_marker("verify-timeouts") in skill_file.read_text()
    config = json.loads((workspace / "opencode.json").read_text())
    actions = {
        rule["action"]
        for rule in config["permissions"]
        if rule.get("effect") == "deny"
    }
    assert {"external_directory", "webfetch", "bash"} <= actions

    activate_skill(workspace, "verify-timeouts", "off")
    assert not skill_file.exists()
    config = json.loads((workspace / "opencode.json").read_text())
    assert any(
        rule.get("action") == "skill"
        and rule.get("resource") == "verify-timeouts"
        and rule.get("effect") == "deny"
        for rule in config["permissions"]
    )


def test_off_prompt_does_not_mention_skill(tmp_path, monkeypatch) -> None:
    _fake_opencode(
        tmp_path,
        monkeypatch,
        'printf "%s\\n" "$@" > "$PWD/args.txt"\nexit 0',
    )
    case = replace(_case(), load="force")
    plugin = _plugin(tmp_path)

    on = run_headless(case, plugin, arm="on")
    on_args = (on.workspace / "args.txt").read_text()
    assert "@verify-timeouts" in on_args

    off = run_headless(case, plugin, arm="off")
    off_args = (off.workspace / "args.txt").read_text()
    assert "@verify-timeouts" not in off_args


def test_scratch_strips_global_skills(tmp_path, monkeypatch) -> None:
    real = tmp_path / "real-home"
    (real / ".config" / "opencode").mkdir(parents=True)
    (real / ".local" / "share" / "opencode").mkdir(parents=True)
    (real / ".local" / "state" / "opencode").mkdir(parents=True)
    (real / ".config" / "opencode" / "opencode.json").write_text(
        json.dumps(
            {
                "provider": {"x": 1},
                "skills": {"paths": ["/secret/skills"]},
            }
        )
    )
    (real / ".local" / "share" / "opencode" / "auth.json").write_text("{}")
    (real / ".local" / "state" / "opencode" / "model.json").write_text("{}")
    monkeypatch.setenv("HOME", str(real))

    scratch = create_scratch()
    try:
        config = json.loads(
            (scratch.home / ".config" / "opencode" / "opencode.json").read_text()
        )
        assert "skills" not in config
        assert config["provider"] == {"x": 1}
        assert (
            scratch.home / ".local" / "share" / "opencode" / "auth.json"
        ).is_file()
    finally:
        shutil.rmtree(scratch.home, ignore_errors=True)


def test_scratch_merges_active_database_credentials(tmp_path, monkeypatch) -> None:
    real = tmp_path / "real-home"
    data = real / ".local" / "share" / "opencode"
    data.mkdir(parents=True)
    (data / "auth.json").write_text(
        json.dumps(
            {
                "deepseek": {"type": "api", "key": "deepseek-key"},
                "opencode-go": {"type": "api", "key": "stale-key"},
            }
        )
    )
    connection = sqlite3.connect(data / "opencode.db")
    connection.execute(
        "create table credential "
        "(integration_id text, value text, active text)"
    )
    connection.executemany(
        "insert into credential values (?, ?, ?)",
        [
            ("opencode-go", json.dumps({"key": "old-key"}), "0"),
            ("opencode-go", json.dumps({"key": "active-key"}), "1"),
        ],
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("HOME", str(real))

    scratch = create_scratch()
    try:
        auth = json.loads(
            (
                scratch.home / ".local" / "share" / "opencode" / "auth.json"
            ).read_text()
        )
        assert auth["opencode-go"]["key"] == "active-key"
        assert auth["deepseek"]["key"] == "deepseek-key"
    finally:
        shutil.rmtree(scratch.home, ignore_errors=True)


def test_execute_bad_case_is_config_error(tmp_path) -> None:
    case_dir = tmp_path / "cases" / "bad"
    case_dir.mkdir(parents=True)
    (case_dir / "case.json").write_text("{not json")
    keep = tmp_path / "report"

    result = cli.execute(
        _plugin(tmp_path), case_dir, arm="on", keep=keep, runs=1
    )

    assert result["reason"] == "config"
    assert (keep / "summary.json").is_file()
