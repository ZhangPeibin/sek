from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmark"))

import benchmark.__main__ as cli  # noqa: E402
from kit.case import Case  # noqa: E402
from kit.diffreview import DiffReviewBench  # noqa: E402
from kit.errors import PreparationError  # noqa: E402
from kit.headless import run as run_headless  # noqa: E402
from kit.plugin import Plugin  # noqa: E402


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
