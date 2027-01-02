from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    ("userinfo", "suffix"),
    [("alice:dummy@", ""), ("", "?token=example-token"), ("alice:dummy@", "?key=sample#private")],
)
def test_update_redacts_source_before_display_and_storage(
    cli: Runner, remote: Path, monkeypatch: pytest.MonkeyPatch, capsys, userinfo, suffix
) -> None:
    repo = "example.invalid:8443/team/repo.git"
    source = f"https://{userinfo}{repo}{suffix}"
    expected = f"https://{repo}"
    # Only the complete input URL can resolve to the local fixture.
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", f"url.{remote}.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", source)
    monkeypatch.setenv("SEK_RULES_REPO", source)
    assert cli.run("update") == 0
    output = capsys.readouterr()
    assert f"Source: {expected}" in output.out.splitlines()
    place = cli.home / ".sek"
    assert json.loads((place / "metadata.json").read_bytes())["source"] == expected
    assert git(["config", "--local", "remote.origin.url"], place / "cache") == expected
    logs = git(["reflog", "show", "--all", "--format=%gs"], place / "cache")
    for value in ("alice", "dummy", "example-token", "key=sample", "#private"):
        assert value not in logs + output.out + output.err
    assert cli.run("rules", "install") == 0
    assert json.loads((cli.project / ".sek/manifest.json").read_bytes())["source"] == expected


def test_update_preserves_local_repo_path(cli: Runner, remote: Path, capsys) -> None:
    repo = remote.rename(remote.with_name("rules@team?#1.git"))
    cli.config(repo)
    assert cli.run("update") == 0
    assert f"Source: {repo}" in capsys.readouterr().out.splitlines()
    assert json.loads((cli.home / ".sek/metadata.json").read_bytes())["source"] == str(repo)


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


@pytest.mark.parametrize("ref", ["does-not-exist", "rules", "--detach"])
def test_failed_update_keeps_previous_cache(cli: Runner, remote: Path, ref: str) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    metadata = cli.home / ".sek" / "metadata.json"
    before = metadata.read_bytes()
    cli.config(remote, ref=ref)
    assert cli.run("update") == 1
    assert metadata.read_bytes() == before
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


@pytest.mark.parametrize("selector", ["v1", "v1-annotated", "stable", "commit"])
def test_update_selects_older_commit(cli: Runner, remote: Path, capsys, selector: str) -> None:
    work = remote.parent / "work"
    git(["clone", str(remote), str(work)], remote.parent)
    git(["config", "user.email", "test@example.com"], work)
    git(["config", "user.name", "Test"], work)
    first = git(["rev-parse", "HEAD"], work)
    git(["tag", "v1"], work)
    git(["tag", "-a", "v1-annotated", "-m", "release"], work)
    git(["branch", "stable"], work)
    rule = Path("rules/team/security.md")
    (work / rule).write_text("new\n", encoding="utf-8")
    git(["commit", "-am", "next"], work)
    git(["push", "origin", "main", "stable", "--tags"], work)

    ref = first if selector == "commit" else selector
    cli.config(remote, ref=ref)
    assert cli.run("update") == 0
    assert f"Resolved: {first}" in capsys.readouterr().out
    place = cli.home / ".sek"
    metadata = json.loads((place / "metadata.json").read_text())
    assert metadata["ref"] == ref
    assert metadata["commit"] == first
    assert (place / "cache" / rule).read_text() == "rule\n"


@pytest.mark.parametrize(
    ("host", "error"),
    [("example.invalid", "git clone failed"), ("[invalid", "invalid rules source URL")],
)
def test_unavailable_source_preserves_cache_and_redacts_credentials(
    cli: Runner, remote: Path, monkeypatch: pytest.MonkeyPatch, capsys, host: str, error: str
) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    place = cli.home / ".sek"
    metadata = (place / "metadata.json").read_bytes()
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("SEK_RULES_REPO", f"https://alice:dummy@{host}/repo?token=example-token")
    assert cli.run("update") == 1
    output = capsys.readouterr()
    assert error in output.err
    for value in ("alice", "dummy", "example-token"):
        assert value not in output.err + output.out
    assert (place / "metadata.json").read_bytes() == metadata
    assert (place / "cache/rules/team/security.md").read_text() == "rule\n"
