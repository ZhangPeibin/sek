from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import Runner, git

START = "<!-- sek-rules:start -->"
END = "<!-- sek-rules:end -->"


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_agents_created(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    text = (cli.project / "AGENTS.md").read_text(encoding="utf-8")
    assert text.count(START) == 1
    assert text.count(END) == 1
    assert ".sek/rules/team/security.md" in text
    assert "tech/" not in text


def test_existing_agents_appended(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    original = "# My project\n\nKeep this.\n"
    (cli.project / "AGENTS.md").write_text(original, encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 0
    text = (cli.project / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith(original)
    assert text.count(START) == 1


def test_valid_block_replaced_in_place(cli: Runner, remote: Path, tmp_path: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    text = (cli.project / "AGENTS.md").read_text(encoding="utf-8")
    custom = text + "\nMy note stays.\n"
    (cli.project / "AGENTS.md").write_text(custom, encoding="utf-8")

    work = tmp_path / "work"
    subprocess.run(["git", "clone", str(remote), str(work)], check=True, capture_output=True)
    git(["config", "user.email", "test@example.com"], work)
    git(["config", "user.name", "Test"], work)
    (work / "rules" / "team" / "extra.md").write_text("extra\n", encoding="utf-8")
    git(["add", "."], work)
    git(["commit", "-m", "extra"], work)
    git(["push", "origin", "main"], work)
    assert cli.run("update") == 0
    assert cli.run("rules", "install", "--team-only") == 0

    updated = (cli.project / "AGENTS.md").read_text(encoding="utf-8")
    assert updated.count(START) == 1
    assert "team/extra.md" in updated
    assert updated.endswith("My note stays.\n")


def test_missing_marker_conflicts(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    broken = f"{START}\n\nno end\n"
    (cli.project / "AGENTS.md").write_text(broken, encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert (cli.project / "AGENTS.md").read_text(encoding="utf-8") == broken


def test_duplicate_marker_conflicts(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    broken = f"{START}\n{START}\n{END}\n"
    (cli.project / "AGENTS.md").write_text(broken, encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert (cli.project / "AGENTS.md").read_text(encoding="utf-8") == broken


def test_reversed_marker_conflicts(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    broken = f"{END}\n{START}\n"
    (cli.project / "AGENTS.md").write_text(broken, encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert (cli.project / "AGENTS.md").read_text(encoding="utf-8") == broken


def test_agents_mentions_global_skill(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    text = (cli.project / "AGENTS.md").read_text(encoding="utf-8")
    assert "task-definition" in text
    assert "sek skills install" in text
    assert "sek rules install" in text
    assert "sek import" not in text
    assert ".sek/skills" not in text
    assert ".sek/workflows" not in text
