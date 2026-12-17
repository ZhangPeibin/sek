from __future__ import annotations

from pathlib import Path

from conftest import Runner


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_setup_installs_skills_and_rules(cli: Runner, remote: Path) -> None:
    (cli.home / ".config" / "opencode").mkdir(parents=True)
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)

    assert cli.run("setup") == 0
    assert (cli.home / ".agents" / "skills" / "task-definition" / "SKILL.md").is_file()
    assert (cli.home / ".config" / "opencode" / "skills" / "task-definition").is_symlink()
    assert (cli.project / ".sek" / "rules" / "tech" / "go" / "architecture.md").is_file()
    assert ".sek/rules/team/security.md" in (cli.project / "AGENTS.md").read_text()


def test_setup_ignores_skill_pycache(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("setup", "--team-only") == 0
    cache = (
        cli.home
        / ".agents"
        / "skills"
        / "task-definition"
        / "scripts"
        / "__pycache__"
    )
    cache.mkdir(parents=True)
    (cache / "check_state.cpython-314.pyc").write_bytes(b"pyc")

    assert cli.run("setup", "--team-only") == 0


def test_setup_team_only(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("setup", "--team-only") == 0
    assert (cli.home / ".agents" / "skills" / "task-definition" / "SKILL.md").is_file()
    assert not (cli.project / ".sek" / "rules" / "tech").exists()


def test_setup_rejects_stack_and_team_only(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("setup", "--stack", "go", "--team-only") == 1


def test_old_commands_are_gone(cli: Runner) -> None:
    assert cli.run("import") == 1
    assert cli.run("list") == 1
