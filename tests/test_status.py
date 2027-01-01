from __future__ import annotations

import json
from pathlib import Path

from conftest import Runner
from test_plan_it_checks import COMPACT_TICKET, TICKET, build_workspace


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
            "goal": "A user can sign in with email and password.",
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


def test_status_reads_compact_toggles_and_legacy_progress_without_edits(cli: Runner, capsys) -> None:
    workspace = cli.project / ".sek/planning/login"
    tickets = workspace / "tickets"
    tickets.mkdir(parents=True)
    legacy = tickets / "T002-login.md"
    legacy.write_text(TICKET.replace("T001", "T002").replace("[ ]", "[x]", 1))
    original = legacy.read_bytes()
    compact = tickets / "T001-login.md"
    for mark, checked in ((" ", 1), ("X", 2), (" ", 1)):
        text = COMPACT_TICKET.replace("[ ]", f"[{mark}]")
        compact.write_text(text)
        assert cli.run("status", "--json") == 0
        [item] = json.loads(capsys.readouterr().out)["workspaces"]
        assert {t["id"]: t["acceptance"] for t in item["tickets"]} == {
            "T001": {"checked": checked, "total": 2},
            "T002": {"checked": 1, "total": 2},
        }
        assert compact.read_text() == text
        assert legacy.read_bytes() == original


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
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(tmp_path / "missing"))
    assert cli.run("status") == 1

    err = capsys.readouterr().err
    assert "plan-it status script is not installed" in err
    assert "Traceback" not in err


def test_status_rejects_malformed_script_output(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "workspace_status.py").write_text("print('not json')\n", encoding="utf-8")
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(scripts))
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
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(scripts))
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
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(scripts))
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


def _script_with_workspace(tmp_path: Path, workspace: dict) -> str:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    summary = {
        "workspaces": 1,
        "by_status": {"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
        "attention": 0,
        "features": 0,
        "tickets": 0,
        "published_issues": 0,
    }
    (scripts / "workspace_status.py").write_text(
        "import json\n"
        f"print(json.dumps({{'schema': 1, 'summary': {summary!r}, "
        f"'workspaces': [{workspace!r}]}}))\n",
        encoding="utf-8",
    )
    return str(scripts)


def test_status_accepts_execution_summary(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    entry = {
        "id": "T001",
        "title": "Login",
        "phase": "in-progress",
        "attempts": 1,
        "commit": "abc1234",
        "note": "working",
        "started_at": "2026-12-22T10:00:00Z",
        "updated_at": "2026-12-22T10:01:00Z",
    }
    workspace = {
        "slug": "login",
        "features": [],
        "tickets": [],
        "implementation": {
            "status": "in-progress",
            "verified": 0,
            "total": 1,
            "problems": [],
            "awaiting_confirmation": False,
        },
        "execution": {
            "started_at": "2026-12-22T10:00:00Z",
            "developing": [entry],
            "verifying": [],
            "retrying": [],
            "ready": ["T002"],
            "next": "T002",
            "failed": [],
            "blocked": [],
            "awaiting_confirmation": False,
            "recent_events": [
                {"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T001"}
            ],
            "events": [
                {"type": "ticket_start", "timestamp": "2026-12-22T10:00:00Z", "ticket": "T001"}
            ],
        },
    }
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", _script_with_workspace(tmp_path, workspace))
    assert cli.run("status", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["workspaces"][0]["execution"]["next"] == "T002"


def test_status_rejects_malformed_execution_summary(
    cli: Runner, tmp_path: Path, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    workspace = {
        "slug": "login",
        "features": [],
        "tickets": [],
        "implementation": {
            "status": "in-progress",
            "verified": 0,
            "total": 0,
            "problems": [],
            "awaiting_confirmation": False,
        },
        "execution": {
            "started_at": None,
            "developing": [],
            "verifying": [],
            "retrying": [],
            "ready": [],
            "next": None,
            "failed": [],
            "blocked": [],
            "awaiting_confirmation": False,
            "recent_events": [],
            "events": "not a list",
        },
    }
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", _script_with_workspace(tmp_path, workspace))
    assert cli.run("status", "--json") == 3
    err = capsys.readouterr().err
    assert "invalid workspace status output" in err
    assert "Traceback" not in err


def test_status_surfaces_failed_script(cli: Runner, tmp_path: Path, monkeypatch, capsys) -> None:
    build_workspace(cli.project)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "workspace_status.py").write_text(
        "import sys\nprint('boom', file=sys.stderr)\nsys.exit(1)\n", encoding="utf-8"
    )
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(scripts))
    assert cli.run("status") == 1
    assert "workspace status failed: boom" in capsys.readouterr().err


def test_project_context_from_local_briefs(cli: Runner, capsys) -> None:
    build_workspace(cli.project)
    planning = cli.project / ".sek/planning"
    for slug, version in (("one", "v2"), ("two", "v3")):
        folder = planning / slug
        folder.mkdir()
        (folder / "requirement-brief.md").write_text(
            f"## Project Goal\nSafe payments\n## Project Version\n{version}\n",
            encoding="utf-8",
        )
        assert cli.run("status", "--json") == 0
        data = json.loads(capsys.readouterr().out)
        assert data["project_goal"] == "Safe payments"
        if slug == "one":
            assert data["project_version"] == "v2"
        else:
            assert "project_version" not in data


def test_status_rejects_malformed_acceptance_text(cli, tmp_path, monkeypatch, capsys):
    build_workspace(cli.project)
    assert cli.run("status", "--json") == 0
    workspace = json.loads(capsys.readouterr().out)["workspaces"][0]
    workspace["tickets"][0]["acceptance_criteria"] = [{"untrusted": "private-value"}]
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", _script_with_workspace(tmp_path, workspace))
    assert cli.run("status", "--json") == 3
    error = capsys.readouterr().err
    assert "malformed ticket" in error and "private-value" not in error
