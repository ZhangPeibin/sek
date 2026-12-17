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
    assert data["summary"] == {
        "workspaces": 1,
        "by_status": {"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
        "attention": 0,
        "features": 1,
        "tickets": 1,
        "published_issues": 0,
    }
    assert item["features"] == [
        {
            "id": "F001",
            "title": "Password login",
            "spec_ready": True,
            "tickets": ["T001"],
        }
    ]
    assert item["tickets"][0]["status"] == "pending"
    assert "Traceback" not in json.dumps(data)


def test_status_text_lists_progress(cli: Runner, capsys) -> None:
    build_workspace(cli.project)
    assert cli.run("status") == 0

    out = capsys.readouterr().out
    assert "Summary: workspaces=1" in out
    assert "features=1" in out
    assert "tickets=1" in out
    assert "login: done REQ-001" in out
    assert "stage: done" in out
    assert "requirement=approved" in out
    assert "tickets=approved" in out
    assert "feature F001 Password login [spec ready] tickets: T001" in out
    assert "ticket T001 Password login [pending] acceptance=0/2" in out


def test_status_without_planning_is_empty(cli: Runner, capsys) -> None:
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data == {
        "schema": 1,
        "project": str(cli.project.resolve()),
        "summary": {
            "workspaces": 0,
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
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


def test_status_rejects_missing_summary_or_hierarchy(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "workspace_status.py"
    script.write_text(
        "import json\n"
        "print(json.dumps({'schema': 1, 'workspaces': [{'slug': 'login'}]}))\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(scripts))
    assert cli.run("status", "--json") == 3
    assert "summary" in capsys.readouterr().err

    summary = {
        "workspaces": 1,
        "by_status": {"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
        "attention": 0,
        "features": 0,
        "tickets": 0,
        "published_issues": 0,
    }
    script.write_text(
        "import json\n"
        f"print(json.dumps({{'schema': 1, 'summary': {summary!r}, 'workspaces': [{{'slug': 'login'}}]}}))\n",
        encoding="utf-8",
    )
    assert cli.run("status", "--json") == 3
    assert "features and tickets" in capsys.readouterr().err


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
