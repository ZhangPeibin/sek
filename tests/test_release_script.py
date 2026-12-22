from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "release.sh"

FAKE_GIT = """#!/bin/sh
printf 'git %s\\n' "$*" >> "$CMD_LOG"
case "$*" in
  "rev-parse --abbrev-ref HEAD") printf '%s\\n' "${FAKE_BRANCH:-main}" ;;
  "status --porcelain --untracked-files=no") printf '%s' "${FAKE_STATUS:-}" ;;
  "rev-parse -q --verify refs/tags/"*)
    if [ -n "${FAKE_TAG_EXISTS:-}" ]; then exit 0; else exit 1; fi ;;
esac
exit 0
"""

FAKE_UV = """#!/bin/sh
printf 'uv %s\\n' "$*" >> "$CMD_LOG"
exit 0
"""

FAKE_GH = """#!/bin/sh
printf 'gh %s\\n' "$*" >> "$CMD_LOG"
exit 0
"""


def make_project(tmp_path: Path, changelog: str | None = None) -> Path:
    project = tmp_path / "project"
    (project / "tools").mkdir(parents=True)
    shutil.copy2(SCRIPT, project / "tools" / "release.sh")
    shutil.copy2(ROOT / "pyproject.toml", project / "pyproject.toml")
    (project / "src" / "sek").mkdir(parents=True)
    shutil.copy2(ROOT / "src" / "sek" / "__init__.py", project / "src" / "sek" / "__init__.py")
    if changelog is None:
        changelog = (
            "# Changelog\n\n"
            "## [Unreleased]\n\n"
            "### Added\n\n"
            "- New thing.\n\n"
            "## [v0.1.0] - 2026-12-09\n\n"
            "- Old thing.\n"
        )
    (project / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, content in (("git", FAKE_GIT), ("uv", FAKE_UV), ("gh", FAKE_GH)):
        path = bin_dir / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)
    return project


def run_release(
    tmp_path: Path,
    project: Path,
    *args: str,
    extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    python_dir = str(Path(sys.executable).parent)
    bin_dir = tmp_path / "bin"
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:{python_dir}:/usr/bin:/bin:/usr/sbin:/sbin"
    env["CMD_LOG"] = str(tmp_path / "commands.log")
    for key in ("FAKE_BRANCH", "FAKE_STATUS", "FAKE_TAG_EXISTS"):
        env.pop(key, None)
    if extra:
        env.update(extra)
    return subprocess.run(
        ["sh", "tools/release.sh", *args],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
    )


def commands(tmp_path: Path) -> list[str]:
    log = tmp_path / "commands.log"
    if not log.exists():
        return []
    return log.read_text(encoding="utf-8").splitlines()


def test_release_updates_files_opens_pr_merges_and_tags(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    completed = run_release(tmp_path, project, "0.2.0")
    assert completed.returncode == 0, completed.stderr
    assert 'version = "0.2.0"' in (project / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.2.0"' in (
        project / "src" / "sek" / "__init__.py"
    ).read_text(encoding="utf-8")
    changelog = (project / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.startswith(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.2.0] - "
    )
    assert "- New thing.\n\n## [v0.1.0] - 2026-12-09" in changelog
    log = commands(tmp_path)
    assert "uv run pytest" in log
    assert "git switch -c chore/release-v0.2.0" in log
    assert "git add pyproject.toml src/sek/__init__.py CHANGELOG.md" in log
    assert "git commit -m chore(release): v0.2.0" in log
    assert "git push -u origin chore/release-v0.2.0" in log
    assert any(
        line.startswith("gh pr create --title chore(release): v0.2.0")
        for line in log
    )
    assert "gh pr checks chore/release-v0.2.0 --watch --interval 10" in log
    assert "gh pr merge chore/release-v0.2.0 --squash --delete-branch" in log
    assert "git switch main" in log
    assert "git pull --ff-only origin main" in log
    assert "git tag -a v0.2.0 -m v0.2.0" in log
    assert "git push origin v0.2.0" in log


def test_no_merge_stops_after_opening_pr(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    completed = run_release(tmp_path, project, "v0.2.0", "--no-merge")
    assert completed.returncode == 0, completed.stderr
    log = commands(tmp_path)
    assert any(line.startswith("gh pr create") for line in log)
    assert not any(line.startswith("gh pr merge") for line in log)
    assert "git tag -a v0.2.0 -m v0.2.0" not in log
    assert "git tag v0.2.0" in completed.stdout


def test_skip_tests_omits_pytest(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    completed = run_release(tmp_path, project, "0.2.0", "--skip-tests")
    assert completed.returncode == 0, completed.stderr
    assert "uv run pytest" not in commands(tmp_path)


def test_dry_run_does_not_edit_or_commit(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    original = (project / "pyproject.toml").read_text(encoding="utf-8")
    completed = run_release(tmp_path, project, "0.2.0", "--dry-run")
    assert completed.returncode == 0, completed.stderr
    assert "Dry run" in completed.stdout
    assert (project / "pyproject.toml").read_text(encoding="utf-8") == original
    log = commands(tmp_path)
    assert not any(line.startswith("git switch") for line in log)
    assert not any(line.startswith("git commit") for line in log)


def test_rejects_invalid_and_older_versions(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    for version in ("0.2", "abc", "0.0.9", "0.1.0"):
        completed = run_release(tmp_path, project, version)
        assert completed.returncode != 0
    assert not commands(tmp_path) or not any(
        line.startswith("git commit") for line in commands(tmp_path)
    )


def test_rejects_dirty_tree_or_existing_tag_or_wrong_branch(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    dirty = run_release(
        tmp_path, project, "0.2.0", extra={"FAKE_STATUS": " M src/sek/cli.py\n"}
    )
    assert dirty.returncode != 0
    assert "uncommitted changes" in dirty.stderr
    tagged = run_release(tmp_path, project, "0.2.0", extra={"FAKE_TAG_EXISTS": "1"})
    assert tagged.returncode != 0
    assert "already exists" in tagged.stderr
    branch = run_release(tmp_path, project, "0.2.0", extra={"FAKE_BRANCH": "feature"})
    assert branch.returncode != 0
    assert "from main" in branch.stderr


def test_empty_unreleased_section_leaves_files_unchanged(tmp_path: Path) -> None:
    changelog = (
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0] - 2026-12-09\n\n- Old thing.\n"
    )
    project = make_project(tmp_path, changelog=changelog)
    completed = run_release(tmp_path, project, "0.2.0")
    assert completed.returncode != 0
    assert "Unreleased" in completed.stderr
    assert 'version = "0.1.0"' in (project / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.1.0"' in (
        project / "src" / "sek" / "__init__.py"
    ).read_text(encoding="utf-8")
