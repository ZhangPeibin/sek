from __future__ import annotations

import json
from pathlib import Path

from conftest import Runner
from test_task_definition_checks import build_workspace


def test_status_json_lists_workspaces(cli: Runner, capsys) -> None:
    build_workspace(cli.project)
    assert cli.run("status", "--json") == 0

    data = json.loads(capsys.readouterr().out)
    assert data["schema"] == 1
    assert data["project"] == str(cli.project.resolve())
    [item] = data["workspaces"]
    assert item["slug"] == "login"
    assert item["path"] == ".sek/planning/login"
    assert item["status"] == "done"
    assert item["current_stage"] == "done"
    assert item["attention"] is None
    assert "Traceback" not in json.dumps(data)


def test_status_text_lists_progress(cli: Runner, capsys) -> None:
    build_workspace(cli.project)
    assert cli.run("status") == 0

    out = capsys.readouterr().out
    assert "login: done REQ-001" in out
    assert "stage: done" in out
    assert "requirement=approved" in out
    assert "tickets=approved" in out


def test_status_without_planning_is_empty(cli: Runner, capsys) -> None:
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data == {
        "schema": 1,
        "project": str(cli.project.resolve()),
        "workspaces": [],
    }

    assert cli.run("status") == 0
    assert "No planning workspaces" in capsys.readouterr().out


def test_status_missing_skill_script_exits_one(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(tmp_path / "missing"))
    assert cli.run("status") == 1

    err = capsys.readouterr().err
    assert "task-definition status script is not installed" in err
    assert "Traceback" not in err


def test_status_rejects_malformed_script_output(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "workspace_status.py").write_text("print('not json')\n", encoding="utf-8")
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(scripts))
    assert cli.run("status") == 3

    err = capsys.readouterr().err
    assert "invalid workspace status output" in err
    assert "Traceback" not in err


def test_status_rejects_wrong_script_shape(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "workspace_status.py").write_text(
        "import json\nprint(json.dumps({'schema': 1, 'workspaces': [{'slug': ''}]}))\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(scripts))
    assert cli.run("status", "--json") == 3
    assert "invalid workspace status output" in capsys.readouterr().err


def test_status_surfaces_failed_script(cli: Runner, tmp_path: Path, monkeypatch, capsys) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "workspace_status.py").write_text(
        "import sys\nprint('boom', file=sys.stderr)\nsys.exit(1)\n", encoding="utf-8"
    )
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(scripts))
    assert cli.run("status") == 1
    assert "workspace status failed: boom" in capsys.readouterr().err
