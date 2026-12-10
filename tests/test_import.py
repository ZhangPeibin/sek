from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import Runner, git, write


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_import_without_cache_exits_two(cli: Runner, capsys) -> None:
    assert cli.run("import") == 2
    assert "sek update" in capsys.readouterr().err


def test_import_go_project(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("import") == 0

    assert (cli.project / ".sek" / "rules" / "team" / "security.md").is_file()
    assert (cli.project / ".sek" / "rules" / "tech" / "go" / "architecture.md").is_file()
    assert not (cli.project / ".sek" / "rules" / "tech" / "rust").exists()
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    metadata = json.loads((cli.home / ".sek" / "metadata.json").read_text())
    assert record["commit"] == metadata["commit"]
    assert record["stacks"] == ["go"]
    assert record["rules"] == sorted(record["rules"])


def test_explicit_stack_overrides_detection(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("import", "--stack", "rust") == 0
    assert (cli.project / ".sek" / "rules" / "tech" / "rust" / "architecture.md").is_file()
    assert not (cli.project / ".sek" / "rules" / "tech" / "go").exists()
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == ["rust"]


def test_team_only(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("import", "--team-only") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []
    assert all(rule.startswith("team/") for rule in record["rules"])
    assert not (cli.project / ".sek" / "rules" / "tech").exists()


def test_detection_flutter_and_react(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "pubspec.yaml").write_text("name: app\n", encoding="utf-8")
    assert cli.run("import") == 0
    assert (cli.project / ".sek" / "rules" / "tech" / "flutter").is_dir()

    for path in (cli.project / ".sek", cli.project / "AGENTS.md"):
        if path.is_dir():
            import shutil
            shutil.rmtree(path)
        else:
            path.unlink()
    (cli.project / "pubspec.yaml").unlink()
    (cli.project / "package.json").write_text(
        json.dumps({"dependencies": {"react": "18"}}), encoding="utf-8"
    )
    assert cli.run("import") == 0
    assert (cli.project / ".sek" / "rules" / "tech" / "react").is_dir()


def test_plain_package_json_selects_no_stack(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_text(json.dumps({"name": "app"}), encoding="utf-8")
    assert cli.run("import") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []
    assert not (cli.project / ".sek" / "rules" / "tech").exists()


def test_import_makes_no_network_call(cli: Runner, remote: Path, tmp_path: Path, monkeypatch) -> None:
    prepare(cli, remote)
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert cli.run("import") == 0


def test_import_is_idempotent(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("import") == 0
    first_manifest = (cli.project / ".sek" / "manifest.json").read_text()
    first_agents = (cli.project / "AGENTS.md").read_text()
    first_rule = (cli.project / ".sek" / "rules" / "team" / "security.md").read_text()

    assert cli.run("import") == 0
    assert (cli.project / ".sek" / "manifest.json").read_text() == first_manifest
    assert (cli.project / "AGENTS.md").read_text() == first_agents
    assert (cli.project / ".sek" / "rules" / "team" / "security.md").read_text() == first_rule


def test_stack_and_team_only_conflict(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import", "--stack", "go", "--team-only") == 1


def test_unknown_stack_rejected(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import", "--stack", "nope") == 1
    assert cli.run("list", "--stack", "nope") == 1


def test_invalid_manifest_shape_exits_three(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    manifest = cli.project / ".sek" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("[]\n", encoding="utf-8")
    assert cli.run("import", "--team-only") == 3
    assert not (cli.project / "AGENTS.md").exists()


def test_package_json_array_selects_no_stack(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_text("[]\n", encoding="utf-8")
    assert cli.run("import") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []


def test_invalid_utf8_manifest_exits_three(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    manifest = cli.project / ".sek" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(b"\xff")
    assert cli.run("import", "--team-only") == 3


def test_invalid_utf8_package_json_is_ignored(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_bytes(b"\xff")
    assert cli.run("import") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []


def test_import_copies_workflows_and_skills(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import") == 0
    project = cli.project
    assert (project / ".sek" / "workflows" / "task-definition" / "workflow.yaml").is_file()
    assert (project / ".sek" / "skills" / "task-definition" / "SKILL.md").is_file()
    record = json.loads((project / ".sek" / "manifest.json").read_text())
    assert record["workflows"] == ["task-definition/workflow.yaml"]
    assert record["skills"] == ["task-definition/SKILL.md"]
    assert record["workflow_hashes"]["task-definition/workflow.yaml"]
    assert record["skill_hashes"]["task-definition/SKILL.md"]
    agents = (project / "AGENTS.md").read_text()
    assert ".sek/workflows/task-definition/workflow.yaml" in agents
    assert ".sek/skills/task-definition/SKILL.md" in agents


def test_locally_modified_workflow_conflicts(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import") == 0
    path = cli.project / ".sek" / "workflows" / "task-definition" / "workflow.yaml"
    path.write_text("id: changed\n", encoding="utf-8")
    assert cli.run("import") == 3


def test_unmanaged_workflow_conflicts(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    path = cli.project / ".sek" / "workflows" / "task-definition" / "workflow.yaml"
    path.parent.mkdir(parents=True)
    path.write_text("mine\n", encoding="utf-8")
    assert cli.run("import") == 3


def test_workflow_import_is_idempotent(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import") == 0
    manifest = cli.project / ".sek" / "manifest.json"
    workflow = cli.project / ".sek" / "workflows" / "task-definition" / "workflow.yaml"
    first_manifest = manifest.read_text()
    first_workflow = workflow.read_text()

    assert cli.run("import") == 0
    assert manifest.read_text() == first_manifest
    assert workflow.read_text() == first_workflow


def test_removed_workflow_is_deleted(cli: Runner, remote: Path, tmp_path: Path) -> None:
    prepare(cli, remote)
    assert cli.run("import") == 0
    workflow = cli.project / ".sek" / "workflows" / "task-definition" / "workflow.yaml"
    assert workflow.is_file()

    work = tmp_path / "work"
    subprocess.run(["git", "clone", str(remote), str(work)], check=True, capture_output=True)
    git(["config", "user.email", "test@example.com"], work)
    git(["config", "user.name", "Test"], work)
    (work / "workflows" / "task-definition" / "workflow.yaml").unlink()
    git(["add", "."], work)
    git(["commit", "-m", "drop workflow"], work)
    git(["push", "origin", "main"], work)

    assert cli.run("update") == 0
    assert cli.run("import") == 0
    assert not workflow.exists()
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["workflows"] == []
