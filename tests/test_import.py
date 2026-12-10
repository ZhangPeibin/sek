from __future__ import annotations

import json
from pathlib import Path

from conftest import Runner, write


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
