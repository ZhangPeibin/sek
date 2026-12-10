from __future__ import annotations

from pathlib import Path

from conftest import Runner


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_unmanaged_collision(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    target = cli.project / ".sek" / "rules" / "team" / "security.md"
    target.parent.mkdir(parents=True)
    target.write_text("mine\n", encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert target.read_text(encoding="utf-8") == "mine\n"
    assert not (cli.project / ".sek" / "manifest.json").exists()


def test_locally_modified_managed_file(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    target = cli.project / ".sek" / "rules" / "team" / "security.md"
    target.write_text("edited\n", encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert target.read_text(encoding="utf-8") == "edited\n"


def test_symlink_in_source_rejected(cli: Runner, remote: Path, tmp_path: Path) -> None:
    prepare(cli, remote)
    outside = tmp_path / "outside.md"
    outside.write_text("escape\n", encoding="utf-8")
    (cli.home / ".sek" / "cache" / "rules" / "team" / "evil.md").symlink_to(outside)
    assert cli.run("rules", "install", "--team-only") == 3


def test_deselected_modified_file_blocks(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("rules", "install") == 0
    target = cli.project / ".sek" / "rules" / "tech" / "go" / "architecture.md"
    target.write_text("edited\n", encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert target.is_file()


def test_failed_import_keeps_previous_manifest(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    before = (cli.project / ".sek" / "manifest.json").read_text()
    target = cli.project / ".sek" / "rules" / "team" / "security.md"
    target.write_text("edited\n", encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert (cli.project / ".sek" / "manifest.json").read_text() == before


def test_symlink_inside_cache_rejected(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    team = cli.home / ".sek" / "cache" / "rules" / "team"
    (team / "evil.md").symlink_to(team / "security.md")
    assert cli.run("rules", "install", "--team-only") == 3


def test_invalid_utf8_agents_exits_three(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "AGENTS.md").write_bytes(b"\xff")
    assert cli.run("rules", "install", "--team-only") == 3
