from __future__ import annotations

import json
import os
from pathlib import Path

from conftest import Runner, git, write

ROOT = Path(__file__).resolve().parents[1]


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_install_links_detected_agent(cli: Runner, remote: Path) -> None:
    (cli.home / ".config" / "opencode").mkdir(parents=True)
    prepare(cli, remote)
    assert cli.run("skills", "install") == 0

    skill = cli.home / ".agents" / "skills" / "task-definition" / "SKILL.md"
    assert skill.is_file()
    assert (skill.parent / "workflow.yaml").is_file()

    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    assert link.is_symlink()
    assert os.readlink(link) == "../../../.agents/skills/task-definition"


def test_install_all_agents(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "all") == 0
    for host in (".claude", ".codex", ".config/opencode", ".cursor"):
        link = cli.home / host / "skills" / "task-definition"
        assert link.is_symlink()


def test_install_copy(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode", "--copy") == 0
    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    assert link.is_dir() and not link.is_symlink()
    assert (link / "SKILL.md").is_file()
    state = json.loads((cli.home / ".sek" / "skills.json").read_text())
    assert state["skills"]["task-definition"]["links"][0]["mode"] == "copy"


def test_install_conflict(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    target = cli.home / ".agents" / "skills" / "task-definition"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("mine\n", encoding="utf-8")
    assert cli.run("skills", "install") == 3


def test_install_is_idempotent(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    state = cli.home / ".sek" / "skills.json"
    first = state.read_text()
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    assert state.read_text() == first


def test_deselected_agent_link_removed(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "all") == 0
    claude = cli.home / ".claude" / "skills" / "task-definition"
    assert claude.is_symlink()
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    assert not claude.exists() and not claude.is_symlink()


def test_invalid_skill_rejected(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    skill = cli.home / ".sek" / "cache" / "skills" / "task-definition" / "SKILL.md"
    skill.write_text("---\nname: task-definition\n---\n", encoding="utf-8")
    assert cli.run("skills", "install") == 1


def test_list_shows_install(cli: Runner, remote: Path, capsys) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    capsys.readouterr()
    assert cli.run("skills", "list") == 0
    out = capsys.readouterr().out
    assert "task-definition" in out
    assert "opencode" in out


def test_quick_change_skill_is_installed_and_listed(
    cli: Runner, remote: Path, capsys
) -> None:
    source = remote.parent / "source"
    skill = ROOT / "skills" / "quick-change" / "SKILL.md"
    write(source, "skills/quick-change/SKILL.md", skill.read_text(encoding="utf-8"))
    git(["add", "."], source)
    git(["commit", "-m", "add quick-change"], source)
    git(["push", str(remote), "main"], source)
    prepare(cli, remote)

    assert cli.run("skills", "install", "--agent", "opencode") == 0
    installed = cli.home / ".agents" / "skills" / "quick-change" / "SKILL.md"
    assert installed.is_file()
    text = installed.read_text(encoding="utf-8")
    assert "name: quick-change" in text
    assert "disable-model-invocation: true" in text
    assert "## Working with Implement" in text
    assert "recommend `implement`" in text
    assert "Do not start Task Definition or `implement` automatically" in text

    capsys.readouterr()
    assert cli.run("skills", "list") == 0
    out = capsys.readouterr().out
    assert "quick-change" in out


def test_uninstall_removes_install(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    canonical = cli.home / ".agents" / "skills" / "task-definition"
    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    state = cli.home / ".sek" / "skills.json"
    assert canonical.is_dir() and link.is_symlink() and state.is_file()

    assert cli.run("skills", "uninstall") == 0
    assert not canonical.exists()
    assert not link.exists() and not link.is_symlink()
    assert not state.exists()
    assert not (cli.home / ".config" / "opencode" / "skills").exists()


def test_uninstall_without_install(cli: Runner) -> None:
    assert cli.run("skills", "uninstall") == 0


def test_uninstall_refuses_modified_copy(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode", "--copy") == 0
    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    (link / "SKILL.md").write_text("edited\n", encoding="utf-8")
    assert cli.run("skills", "uninstall") == 3
    assert (link / "SKILL.md").read_text(encoding="utf-8") == "edited\n"
    assert (cli.home / ".sek" / "skills.json").is_file()


def test_install_ignores_installed_pycache(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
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

    assert cli.run("skills", "install", "--agent", "opencode") == 0
    state = json.loads((cli.home / ".sek" / "skills.json").read_text())
    recorded = state["skills"]["task-definition"]["files"]
    assert not any("__pycache__" in name or name.endswith(".pyc") for name in recorded)


def test_install_ignores_pycache_in_cached_skill(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    cache = (
        cli.home
        / ".sek"
        / "cache"
        / "skills"
        / "task-definition"
        / "scripts"
        / "__pycache__"
    )
    cache.mkdir(parents=True)
    (cache / "check_state.cpython-314.pyc").write_bytes(b"pyc")

    assert cli.run("skills", "install", "--agent", "opencode") == 0
    state = json.loads((cli.home / ".sek" / "skills.json").read_text())
    recorded = state["skills"]["task-definition"]["files"]
    assert "SKILL.md" in recorded
    assert not any(name.endswith(".pyc") for name in recorded)


def test_install_copy_ignores_pycache(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode", "--copy") == 0
    copy = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    cache = copy / "scripts" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "planning_common.cpython-314.pyc").write_bytes(b"pyc")

    assert cli.run("skills", "install", "--agent", "opencode", "--copy") == 0
    assert copy.is_dir() and not copy.is_symlink()


def test_install_still_rejects_extra_file(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    extra = cli.home / ".agents" / "skills" / "task-definition" / "scripts" / "extra.py"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_text("print('extra')\n", encoding="utf-8")

    assert cli.run("skills", "install", "--agent", "opencode") == 3
    assert extra.is_file()


def test_reinstall_replaces_managed_install(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode") == 0
    canonical = cli.home / ".agents" / "skills" / "task-definition"
    assert canonical.is_dir()

    assert cli.run("skills", "reinstall", "--agent", "opencode") == 0
    assert (canonical / "SKILL.md").is_file()
    assert not canonical.is_symlink()
    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    assert link.is_symlink()


def test_reinstall_refuses_foreign_path(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    foreign = cli.home / "elsewhere"
    foreign.mkdir()
    canonical = cli.home / ".agents" / "skills" / "task-definition"
    canonical.parent.mkdir(parents=True)
    canonical.symlink_to(foreign)

    assert cli.run("skills", "reinstall", "--agent", "opencode") == 3
    assert canonical.is_symlink()


def test_reinstall_force_replaces_foreign_path(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    foreign = cli.home / "elsewhere"
    foreign.mkdir()
    canonical = cli.home / ".agents" / "skills" / "task-definition"
    canonical.parent.mkdir(parents=True)
    canonical.symlink_to(foreign)

    assert cli.run("skills", "reinstall", "--agent", "opencode", "--force") == 0
    assert canonical.is_dir()
    assert not canonical.is_symlink()


def test_reinstall_force_removes_modified_copy(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("skills", "install", "--agent", "opencode", "--copy") == 0
    link = cli.home / ".config" / "opencode" / "skills" / "task-definition"
    (link / "SKILL.md").write_text("edited\n", encoding="utf-8")

    assert cli.run("skills", "reinstall", "--agent", "opencode", "--copy") == 3
    assert cli.run("skills", "reinstall", "--agent", "opencode", "--copy", "--force") == 0
    assert (link / "SKILL.md").read_text(encoding="utf-8") != "edited\n"
