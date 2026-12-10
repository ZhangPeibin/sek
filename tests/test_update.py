from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import Runner, git


def test_update_populates_cache(cli: Runner, remote: Path, capsys) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    place = cli.home / ".sek"
    assert (place / "cache" / "rules" / "team" / "security.md").is_file()
    assert (place / "cache" / "rules" / "tech" / "go" / "architecture.md").is_file()
    metadata = json.loads((place / "metadata.json").read_text(encoding="utf-8"))
    assert len(metadata["commit"]) == 40
    assert "updated" in capsys.readouterr().out


def test_update_resolves_new_commit(cli: Runner, remote: Path, tmp_path: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    first = json.loads((cli.home / ".sek" / "metadata.json").read_text())["commit"]

    work = tmp_path / "work"
    subprocess.run(["git", "clone", str(remote), str(work)], check=True, capture_output=True)
    git(["config", "user.email", "test@example.com"], work)
    git(["config", "user.name", "Test"], work)
    (work / "rules" / "team" / "new.md").write_text("new\n", encoding="utf-8")
    git(["add", "."], work)
    git(["commit", "-m", "next"], work)
    git(["push", "origin", "main"], work)

    assert cli.run("update") == 0
    second = json.loads((cli.home / ".sek" / "metadata.json").read_text())["commit"]
    assert second != first
    assert (cli.home / ".sek" / "cache" / "rules" / "team" / "new.md").is_file()


def test_failed_update_keeps_previous_cache(cli: Runner, remote: Path, capsys) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    commit = json.loads((cli.home / ".sek" / "metadata.json").read_text())["commit"]
    cli.config(remote, ref="does-not-exist")
    assert cli.run("update") == 1
    assert json.loads((cli.home / ".sek" / "metadata.json").read_text())["commit"] == commit
    assert (cli.home / ".sek" / "cache" / "rules" / "team" / "security.md").is_file()


def test_list_without_cache_exits_two(cli: Runner, capsys) -> None:
    assert cli.run("rules", "list") == 2
    assert "sek update" in capsys.readouterr().err


def test_list_shows_team_and_stacks(cli: Runner, remote: Path, capsys) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    capsys.readouterr()
    assert cli.run("rules", "list") == 0
    out = capsys.readouterr().out
    assert "ai-engineering-rules.md" in out
    assert "go (3 rules)" in out
    assert "rust (3 rules)" in out


def test_update_does_not_touch_project(cli: Runner, remote: Path) -> None:
    before = sorted(path.name for path in cli.project.iterdir())
    cli.config(remote)
    assert cli.run("update") == 0
    assert sorted(path.name for path in cli.project.iterdir()) == before
