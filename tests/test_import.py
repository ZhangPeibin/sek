from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from conftest import Runner


def prepare(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0


def test_import_without_cache_exits_two(cli: Runner, capsys) -> None:
    assert cli.run("rules", "install") == 2
    assert "sek update" in capsys.readouterr().err


def test_import_go_project(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("rules", "install") == 0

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
    assert cli.run("rules", "install", "--stack", "rust") == 0
    assert (cli.project / ".sek" / "rules" / "tech" / "rust" / "architecture.md").is_file()
    assert not (cli.project / ".sek" / "rules" / "tech" / "go").exists()
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == ["rust"]


def test_team_only(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("rules", "install", "--team-only") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []
    assert all(rule.startswith("team/") for rule in record["rules"])
    assert not (cli.project / ".sek" / "rules" / "tech").exists()


def test_detection_flutter_and_react(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "pubspec.yaml").write_text("name: app\n", encoding="utf-8")
    assert cli.run("rules", "install") == 0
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
    assert cli.run("rules", "install") == 0
    assert (cli.project / ".sek" / "rules" / "tech" / "react").is_dir()


def test_plain_package_json_selects_no_stack(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_text(json.dumps({"name": "app"}), encoding="utf-8")
    assert cli.run("rules", "install") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []
    assert not (cli.project / ".sek" / "rules" / "tech").exists()


def test_import_makes_no_network_call(cli: Runner, remote: Path, tmp_path: Path, monkeypatch) -> None:
    prepare(cli, remote)
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert cli.run("rules", "install") == 0


def test_import_is_idempotent(cli: Runner, remote: Path) -> None:
    (cli.project / "go.mod").write_text("module example\n", encoding="utf-8")
    prepare(cli, remote)
    assert cli.run("rules", "install") == 0
    first_manifest = (cli.project / ".sek" / "manifest.json").read_text()
    first_agents = (cli.project / "AGENTS.md").read_text()
    first_rule = (cli.project / ".sek" / "rules" / "team" / "security.md").read_text()

    assert cli.run("rules", "install") == 0
    assert (cli.project / ".sek" / "manifest.json").read_text() == first_manifest
    assert (cli.project / "AGENTS.md").read_text() == first_agents
    assert (cli.project / ".sek" / "rules" / "team" / "security.md").read_text() == first_rule


def test_stack_and_team_only_conflict(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--stack", "go", "--team-only") == 1


def test_unknown_stack_rejected(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--stack", "nope") == 1
    assert cli.run("rules", "list", "--stack", "nope") == 1


def test_invalid_manifest_shape_exits_three(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    manifest = cli.project / ".sek" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("[]\n", encoding="utf-8")
    assert cli.run("rules", "install", "--team-only") == 3
    assert not (cli.project / "AGENTS.md").exists()


def test_package_json_array_selects_no_stack(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_text("[]\n", encoding="utf-8")
    assert cli.run("rules", "install") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []


def test_invalid_utf8_manifest_exits_three(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    manifest = cli.project / ".sek" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(b"\xff")
    assert cli.run("rules", "install", "--team-only") == 3


def test_invalid_utf8_package_json_is_ignored(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    (cli.project / "package.json").write_bytes(b"\xff")
    assert cli.run("rules", "install") == 0
    record = json.loads((cli.project / ".sek" / "manifest.json").read_text())
    assert record["stacks"] == []


def test_import_does_not_copy_skills_or_workflows(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    assert cli.run("rules", "install") == 0
    project = cli.project
    assert not (project / ".sek" / "skills").exists()
    assert not (project / ".sek" / "workflows").exists()
    record = json.loads((project / ".sek" / "manifest.json").read_text())
    assert "skills" not in record
    assert "workflows" not in record


def _legacy_manifest(path: Path, body: bytes) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "source": "legacy",
                "ref": "main",
                "commit": "c" * 40,
                "imported_at": "2026-12-10T00:00:00Z",
                "stacks": [],
                "rules_dir": ".sek/rules",
                "rules": [],
                "hashes": {},
                "skills_dir": ".sek/skills",
                "skills": ["plan-it/SKILL.md"],
                "skill_hashes": {
                    "plan-it/SKILL.md": hashlib.sha256(body).hexdigest()
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )


def test_import_cleans_legacy_skill_import(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    legacy = cli.project / ".sek" / "skills" / "plan-it" / "SKILL.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("old\n", encoding="utf-8")
    _legacy_manifest(cli.project / ".sek" / "manifest.json", b"old\n")

    assert cli.run("rules", "install", "--team-only") == 0
    assert not (cli.project / ".sek" / "skills").exists()


def test_import_blocks_on_modified_legacy_skill(cli: Runner, remote: Path) -> None:
    prepare(cli, remote)
    legacy = cli.project / ".sek" / "skills" / "plan-it" / "SKILL.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("changed\n", encoding="utf-8")
    _legacy_manifest(cli.project / ".sek" / "manifest.json", b"old\n")

    assert cli.run("rules", "install", "--team-only") == 3
    assert legacy.read_text(encoding="utf-8") == "changed\n"


def _snapshot(project: Path) -> dict[Path, bytes | Path | None]:
    return {
        path.relative_to(project): (
            path.readlink() if path.is_symlink() else path.read_bytes() if path.is_file() else None
        )
        for path in project.rglob("*")
    }


@pytest.fixture
def pending_update(cli: Runner, remote: Path) -> Runner:
    prepare(cli, remote)
    assert cli.run("rules", "install", "--stack", "python") == 0
    sek = cli.project / ".sek"
    manifest = sek / "manifest.json"
    record = json.loads(manifest.read_text())
    for kind in ("workflow", "skill"):
        directory = f".sek/{kind}s"
        target = cli.project / directory / "old.md"
        target.parent.mkdir()
        target.write_bytes(b"old")
        record[f"{kind}s_dir"] = directory
        record[f"{kind}s"] = ["old.md"]
        record[f"{kind}_hashes"] = {"old.md": hashlib.sha256(b"old").hexdigest()}
    manifest.write_text(json.dumps(record))
    team = cli.home / ".sek/cache/rules/team"
    (team / "security.md").write_bytes(b"updated")
    (team / "new.md").write_bytes(b"new")
    return cli


def test_deselection_conflict_preserves_project_and_allows_retry(pending_update: Runner, capsys) -> None:
    cli = pending_update
    agents = cli.project / "AGENTS.md"
    agents.write_bytes(b"before\r\n" + agents.read_bytes() + b"after\r\n")
    rules = cli.project / ".sek/rules"
    edited = rules / "tech/python/testing.md"
    original = edited.read_bytes()
    edited.write_bytes(b"local")
    before = _snapshot(cli.project)
    assert cli.run("rules", "install", "--team-only") == 3
    assert "tech/python/testing.md" in capsys.readouterr().err
    assert _snapshot(cli.project) == before

    edited.write_bytes(original)
    assert cli.run("rules", "install", "--team-only") == 0
    assert not (cli.project / ".sek/skills").exists()
    assert not (cli.project / ".sek/workflows").exists()
    assert (rules / "team/security.md").read_bytes() == b"updated"
    assert (rules / "team/new.md").read_bytes() == b"new"
    assert not (rules / "tech").exists()
    record = json.loads((cli.project / ".sek/manifest.json").read_bytes())
    assert record["stacks"] == []
    assert record["hashes"] == {
        str(path.relative_to(rules)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in rules.rglob("*.md")
    }
    assert record["rules"] == sorted(record["hashes"])
    assert agents.read_bytes().startswith(b"before\r\n")
    assert agents.read_bytes().endswith(b"after\r\n")
    assert "tech/python" not in agents.read_text()
    assert all(f".sek/rules/{rule}" in agents.read_text() for rule in record["rules"])
    installed = _snapshot(cli.project)
    assert cli.run("rules", "install", "--team-only") == 0
    assert _snapshot(cli.project) == installed


@pytest.mark.parametrize("conflict", ["unmanaged", "legacy", "markers", "link", "agents-link"])
def test_preflight_conflict_preserves_legacy_files(pending_update: Runner, conflict: str) -> None:
    cli = pending_update
    sek = cli.project / ".sek"
    if conflict == "unmanaged":
        (sek / "rules/team/new.md").write_bytes(b"mine")
    elif conflict == "legacy":
        (sek / "skills/old.md").write_bytes(b"edited")
    elif conflict == "markers":
        (cli.project / "AGENTS.md").write_bytes(b"<!-- sek-rules:start -->")
    elif conflict == "link":
        path = sek / "rules/tech/python/testing.md"
        path.unlink()
        path.symlink_to(cli.home / "outside")
    else:
        path = cli.project / "AGENTS.md"
        path.unlink()
        path.symlink_to(cli.home / "outside")
    before = _snapshot(cli.project)
    assert cli.run("rules", "install", "--team-only") == 3
    assert _snapshot(cli.project) == before


def _fail_once(monkeypatch, target: Path) -> None:
    replace = os.replace
    unlink = Path.unlink
    failed = False

    def check(path: Path) -> None:
        nonlocal failed
        if path == target and not failed:
            failed = True
            raise OSError(f"injected failure at {path.name}")

    def fail_replace(source, dest, **kwargs):
        replace(source, dest, **kwargs)
        check(Path(dest))

    def fail_unlink(path, **kwargs):
        unlink(path, **kwargs)
        check(path)

    monkeypatch.setattr(os, "replace", fail_replace)
    monkeypatch.setattr(Path, "unlink", fail_unlink)


_WRITES = [".sek/rules/team/security.md", ".sek/manifest.json", "AGENTS.md"]


@pytest.mark.parametrize("target", _WRITES)
def test_failed_first_install_restores_empty_project(cli: Runner, remote, monkeypatch, target) -> None:
    prepare(cli, remote)
    _fail_once(monkeypatch, cli.project / target)
    assert cli.run("rules", "install", "--team-only") == 1
    assert _snapshot(cli.project) == {}
    assert cli.run("rules", "install", "--team-only") == 0


@pytest.mark.parametrize("target", _WRITES + [".sek/skills/old.md", ".sek/rules/tech/python/testing.md"])
def test_failed_upgrade_restores_project(pending_update: Runner, monkeypatch, target) -> None:
    cli = pending_update
    before = _snapshot(cli.project)
    _fail_once(monkeypatch, cli.project / target)
    assert cli.run("rules", "install", "--team-only") == 1
    assert _snapshot(cli.project) == before
    assert cli.run("rules", "install", "--team-only") == 0


def test_blocked_recovery_reports_path_and_restores_other_files(
    pending_update: Runner, monkeypatch, capsys
) -> None:
    cli = pending_update
    before = _snapshot(cli.project)
    _fail_once(monkeypatch, cli.project / "AGENTS.md")
    unlink = Path.unlink
    blocked = Path(".sek/rules/team/new.md")

    def deny_unlink(path, **kwargs):
        if path == cli.project / blocked:
            raise PermissionError("denied")
        unlink(path, **kwargs)

    monkeypatch.setattr(Path, "unlink", deny_unlink)
    assert cli.run("rules", "install", "--team-only") == 1
    error = capsys.readouterr().err
    assert "injected failure" in error
    assert "not restored" in error and str(blocked) in error
    assert _snapshot(cli.project) == {**before, blocked: b"new"}


@pytest.mark.parametrize("options", [(), ("--stack", "rust"), ("--team-only",)])
def test_dry_run_matches_upgrade_file_changes(pending_update: Runner, capsys, options) -> None:
    cli = pending_update
    (cli.project / "go.mod").touch()
    before = _snapshot(cli.project)
    home = _snapshot(cli.home)
    capsys.readouterr()
    assert cli.run("rules", "install", "--dry-run", *options) == 0
    preview = capsys.readouterr().out.splitlines()
    assert _snapshot(cli.project) == before
    assert _snapshot(cli.home) == home

    assert cli.run("rules", "install", *options) == 0
    after = _snapshot(cli.project)
    expected = []
    for path in before.keys() | after.keys():
        if before.get(path) == after.get(path):
            continue
        action = "Add" if path not in before else "Delete" if path not in after else "Update"
        expected.append(f"{action} {path}")
    assert preview[0] == "Dry run:"
    assert sorted(preview[1:]) == sorted(expected)


def test_dry_run_first_install_and_no_changes(cli: Runner, remote: Path, capsys) -> None:
    prepare(cli, remote)
    home = _snapshot(cli.home)
    capsys.readouterr()
    assert cli.run("rules", "install", "--dry-run") == 0
    preview = capsys.readouterr().out.splitlines()
    assert "Add AGENTS.md" in preview
    assert "Add .sek/manifest.json" in preview
    assert "Add .sek/rules/team/security.md" in preview
    assert _snapshot(cli.project) == {}
    assert _snapshot(cli.home) == home

    assert cli.run("rules", "install") == 0
    before = _snapshot(cli.project)
    capsys.readouterr()
    assert cli.run("rules", "install", "--dry-run") == 0
    assert "No changes" in capsys.readouterr().out
    assert _snapshot(cli.project) == before
    assert _snapshot(cli.home) == home


@pytest.mark.parametrize("suffix", ["", "?token=example-token#private"])
def test_install_and_preview_are_stable_with_legacy_source_metadata(
    cli: Runner, remote: Path, monkeypatch: pytest.MonkeyPatch, capsys, suffix: str
) -> None:
    prepare(cli, remote)
    metadata = cli.home / ".sek/metadata.json"
    data = json.loads(metadata.read_bytes())
    data["source"] = f"https://alice:dummy@example.invalid/repo.git{suffix}"
    metadata.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr("sek.importer._now", lambda: "2026-01-01T00:00:00Z")
    assert cli.run("rules", "install") == 0
    manifest = cli.project / ".sek/manifest.json"
    assert json.loads(manifest.read_bytes())["source"] == "https://example.invalid/repo.git"
    installed = _snapshot(cli.project)
    home = _snapshot(cli.home)

    monkeypatch.setattr("sek.importer._now", lambda: "2026-01-02T00:00:00Z")
    capsys.readouterr()
    assert cli.run("rules", "install", "--dry-run") == 0
    assert "No changes" in capsys.readouterr().out
    assert _snapshot(cli.project) == installed
    assert _snapshot(cli.home) == home
    assert cli.run("rules", "install") == 0
    assert _snapshot(cli.project) == installed

    data["source"] = "https://example.invalid/other.git"
    metadata.write_text(json.dumps(data), encoding="utf-8")
    assert cli.run("rules", "install", "--dry-run") == 0
    assert "Update .sek/manifest.json" in capsys.readouterr().out
    assert _snapshot(cli.project) == installed


@pytest.mark.parametrize(("blocker", "code"), [("missing", 2), ("stale", 2), ("edited", 3)])
def test_dry_run_reports_install_blockers(cli: Runner, remote: Path, capsys, blocker, code) -> None:
    if blocker != "missing":
        prepare(cli, remote)
    if blocker == "stale":
        from sek import __version__

        (cli.home / ".sek/release").write_text(f"v{__version__}")
    if blocker == "edited":
        assert cli.run("rules", "install") == 0
        (cli.project / ".sek/rules/team/git.md").write_bytes(b"local")

    before = _snapshot(cli.project)
    home = _snapshot(cli.home)
    capsys.readouterr()
    assert cli.run("rules", "install", "--dry-run") == code
    error = capsys.readouterr().err
    assert error
    assert _snapshot(cli.project) == before
    assert _snapshot(cli.home) == home
    assert cli.run("rules", "install") == code
    assert capsys.readouterr().err == error
    assert _snapshot(cli.project) == before
    assert _snapshot(cli.home) == home
