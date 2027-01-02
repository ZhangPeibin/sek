from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from conftest import Runner, write
from test_plan_it_checks import build_workspace


@pytest.fixture
def installed(cli: Runner, remote: Path) -> Runner:
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run("setup", "--agent", "codex", "--stack", "rust,go") == 0
    return cli


def diagnose(cli: Runner, capsys, code: int) -> dict[str, str]:
    capsys.readouterr()
    assert cli.run("doctor") == code
    text = capsys.readouterr()
    assert cli.run("doctor", "--json") == code
    machine = capsys.readouterr()
    assert text.err == machine.err == ""
    assert "private-marker" not in text.out + machine.out
    data = json.loads(machine.out)
    assert data["exit_code"] == code
    assert text.out.splitlines() == [
        f"{item['name']}: {item['status']} {item['detail']}".rstrip()
        for item in data["checks"]
    ]
    return {item["name"]: item["status"] for item in data["checks"]}


def snapshot(cli: Runner) -> dict:
    return {
        path: (path.lstat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
        for root in (cli.home, cli.project)
        for path in root.rglob("*")
    }


def test_repeated_stack_keeps_diagnostics_and_preview_clean(installed, capsys) -> None:
    cli = installed
    original = (cli.project / "AGENTS.md").read_bytes()
    assert cli.run("setup", "--agent", "codex", "--stack", "rust,go,rust") == 0
    assert diagnose(cli, capsys, 0)["AGENTS.md"] == "ok"
    assert (cli.project / "AGENTS.md").read_bytes() == original
    assert cli.run("rules", "install", "--stack", "rust,go", "--dry-run") == 0
    assert "No changes." in capsys.readouterr().out


def test_diagnostics_are_read_only_with_and_without_planning(installed, capsys) -> None:
    before = snapshot(installed)
    checks = diagnose(installed, capsys, 0)
    assert checks.pop("planning") == "empty"
    assert {"cli", "cache", "manifest", "AGENTS.md", "stacks", "skills", "rules"} <= checks.keys()
    assert set(checks.values()) == {"ok"}
    assert before == snapshot(installed)
    build_workspace(installed.project)
    scripts = installed.home / ".sek/cache/skills/plan-it/scripts"
    shutil.copytree(Path(__file__).parents[1] / "skills/plan-it/scripts", scripts,
                    ignore=shutil.ignore_patterns("__pycache__"))
    # A healthy cache can supply the script before it is installed.
    assert diagnose(installed, capsys, 0)["planning/login"] == "ok"
    assert installed.run("skills", "install") == 0
    before = snapshot(installed)
    assert diagnose(installed, capsys, 0)["planning/login"] == "ok"
    assert before == snapshot(installed)
    write(installed.home, ".sek/metadata.json", "{}")
    assert diagnose(installed, capsys, 2)["planning/login"] == "ok"


def test_reports_edits_and_commit_mismatch_together(installed, capsys) -> None:
    write(installed.project, ".sek/rules/team/git.md", "private-marker")
    state = installed.home / ".sek/skills.json"
    record = json.loads(state.read_text())
    record["commit"] = "a" * 40
    state.write_text(json.dumps(record))
    checks = diagnose(installed, capsys, 3)
    assert checks[".sek/rules/team/git.md"] == "modified"
    assert checks["rules vs skills"] == checks["cache vs skills"] == "mismatch"


def test_missing_cache_preserves_independent_checks(installed, capsys) -> None:
    (installed.home / ".sek/cache").rename(installed.home / "old")
    checks = diagnose(installed, capsys, 2)
    assert checks["cache"] == "missing"
    assert checks["cache vs rules"] == checks["stacks"] == "unknown"
    assert checks["rules vs skills"] == "ok"


def test_malformed_manifest_and_unreadable_planning(installed, capsys) -> None:
    write(installed.project, ".sek/manifest.json", '{"schema_version":"private-marker"}')
    write(installed.project, ".sek/planning", "private-marker")
    checks = diagnose(installed, capsys, 3)
    assert checks["manifest"] == "invalid"
    assert checks["rules"] == checks["cache vs rules"] == "unknown"
    assert checks["planning"] == "unreadable"


def test_independent_failures_are_redacted(installed, capsys) -> None:
    write(installed.project, "AGENTS.md", "<!-- sek-rules:start -->private-marker")
    (installed.home / ".agents/skills/plan-it/SKILL.md").unlink()
    workspace = build_workspace(installed.project)
    write(workspace, "metadata/workflow.yaml", "workflow: private-marker")
    checks = diagnose(installed, capsys, 3)
    assert checks["AGENTS.md"] == checks["planning/login"] == "invalid"
    assert checks[".agents/skills/plan-it/SKILL.md"] == "missing"


def test_bad_cache_and_skill_records_are_not_echoed(installed, capsys) -> None:
    write(installed.home, ".sek/metadata.json", '{"source":"https://private-marker@host"}')
    write(installed.home, ".sek/skills.json", '{"skills":{"private-marker":null}}')
    checks = diagnose(installed, capsys, 2)
    assert checks["cache"] == checks["skills"] == "invalid"
    assert checks["rules vs skills"] == "unknown"


def test_stale_pinned_cache_is_not_used(installed, capsys) -> None:
    from sek import __version__

    write(installed.home, ".sek/release", f"v{__version__}")
    checks = diagnose(installed, capsys, 2)
    assert checks["cli"] == "ok"
    assert checks["cache"] == "invalid"
    assert checks["cache vs rules"] == "unknown"


def test_does_not_run_unrecorded_installed_script(installed, capsys) -> None:
    build_workspace(installed.project)
    write(installed.home, ".agents/skills/plan-it/scripts/workspace_status.py",
          "from pathlib import Path\nPath('side-effect').touch()\n")
    checks = diagnose(installed, capsys, 3)
    assert checks["planning"] == "unknown"
    assert not (installed.project / "side-effect").exists()


def test_malformed_status_payload_is_redacted(installed, capsys, monkeypatch) -> None:
    build_workspace(installed.project)
    scripts = installed.home / "scripts"
    monkeypatch.setenv("SEK_PLAN_IT_SCRIPTS", str(scripts))
    write(scripts, "workspace_status.py", "print('private-marker')\n")
    assert diagnose(installed, capsys, 3)["planning"] == "invalid"


def test_missing_installation_does_not_bootstrap(cli, capsys) -> None:
    checks = diagnose(cli, capsys, 2)
    assert checks["cache"] == checks["manifest"] == checks["skills"] == "missing"
    assert not snapshot(cli)


def test_manifest_stacks_must_match_managed_paths(installed, capsys) -> None:
    path = installed.project / ".sek/manifest.json"
    record = json.loads(path.read_text())
    record["stacks"] = ["react"]
    path.write_text(json.dumps(record))
    checks = diagnose(installed, capsys, 3)
    assert checks["manifest"] == "invalid"
    assert checks["stacks"] == checks["cache vs rules"] == "unknown"


def test_cache_requires_mandatory_team_rule(installed, capsys) -> None:
    (installed.home / ".sek/cache/rules/team/ai-engineering-rules.md").unlink()
    checks = diagnose(installed, capsys, 2)
    assert checks["cache"] == "invalid"
    assert checks["stacks"] == checks["cache vs rules"] == "unknown"
    assert checks["rules vs skills"] == "ok"


def test_invalid_cache_cannot_supply_planning_script(installed, capsys) -> None:
    build_workspace(installed.project)
    write(installed.home, ".sek/metadata.json", "{}")
    write(installed.home, ".sek/cache/skills/plan-it/scripts/workspace_status.py",
          "from pathlib import Path\nPath('side-effect').touch()\n")
    checks = diagnose(installed, capsys, 2)
    assert not (installed.project / "side-effect").exists()
    assert checks["planning"] == "unknown"
