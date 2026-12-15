from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "benchmark/task-definition"))

from checks.dryrun import _grade, _planning, _ticket, run_dryrun  # noqa: E402
from task_definition_helpers import build_run  # noqa: E402

RUNNER = ROOT / "benchmark/task-definition/runner/__main__.py"


def runner_module():
    spec = importlib.util.spec_from_file_location("task_definition_runner", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_opencode(tmp_path: Path, monkeypatch, body: str) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    script = bin_dir / "opencode"
    script.write_text("#!/bin/sh\n" + body + "\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def test_dryrun_pass_needs_ticket_and_an_acceptance_criterion() -> None:
    ticket = "# T001 Demo\n\n- **AC-01**: A criterion.\n"
    report = "T001 changes `service/version.py`. It satisfies AC-01. Tests cover it."
    result = _grade(ticket, report, "")
    assert result["pass"] is True
    assert result["cited"] == ["AC-01"]
    assert result["open_questions"] == 0


def test_dryrun_fails_when_the_ticket_is_not_cited() -> None:
    ticket = "# T001 Demo\n\n- **AC-01**: A criterion.\n"
    result = _grade(ticket, "I would change the service.", "")
    assert result["pass"] is False


def test_dryrun_counts_open_questions() -> None:
    ticket = "# T001 Demo\n\n- **AC-01**: A criterion.\n"
    ambiguity = "Which currency?\nIs the window fixed?\n"
    result = _grade(ticket, "T001 satisfies AC-01.", ambiguity)
    assert result["asks_questions"] is True
    assert result["open_questions"] == 2


def test_planning_and_ticket_are_found(tmp_path: Path) -> None:
    _, workspace = build_run(tmp_path)
    planning = _planning(tmp_path / "run-1")
    assert planning is not None
    ticket = _ticket(planning)
    assert ticket is not None
    assert ticket.name.startswith("T001")


def test_configure_arm_hides_and_installs_the_skill(tmp_path: Path) -> None:
    module = runner_module()
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    module.configure_arm(workspace, "off", False)
    config = json.loads((workspace / "opencode.json").read_text())
    assert any(
        rule.get("action") == "skill"
        and rule.get("resource") == "task-definition"
        and rule.get("effect") == "deny"
        for rule in config["permissions"]
    )
    assert not (workspace / ".opencode/skills/task-definition").exists()

    module.configure_arm(workspace, "on", True)
    skill = workspace / ".opencode/skills/task-definition/SKILL.md"
    assert skill.is_file()
    config = json.loads((workspace / "opencode.json").read_text())
    assert any(
        rule.get("action") == "skill"
        and rule.get("resource") == "task-definition"
        and rule.get("effect") == "allow"
        for rule in config["permissions"]
    )


def test_run_dryrun_grades_a_written_note(tmp_path: Path, monkeypatch) -> None:
    module = runner_module()
    case, _ = build_run(tmp_path)
    fake_opencode(
        tmp_path,
        monkeypatch,
        "printf '%s\\n' 'T001 changes README.md and satisfies AC-01. Tests cover it.' "
        "> IMPLEMENTATION.md\n"
        "cat IMPLEMENTATION.md",
    )
    result = run_dryrun(tmp_path / "run-1", case, tmp_path / "dryrun", model=None)
    assert result["pass"] is True
    assert result["ticket"] == "T001"
    assert "AC-01" in result["cited"]
    assert result["mentions_tests"] is True
    assert (tmp_path / "dryrun" / "dryrun.json").is_file()
