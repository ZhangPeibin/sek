from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from sek.cli import main


def git(args: list[str], cwd: Path) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return completed.stdout.strip()


def write(project: Path, relative: str, text: str = "rule\n") -> None:
    path = project / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    git(["init", "-b", "main"], source)
    git(["config", "user.email", "test@example.com"], source)
    git(["config", "user.name", "Test"], source)
    write(source, "rules/team/ai-engineering-rules.md")
    write(source, "rules/team/security.md")
    write(source, "rules/team/git.md")
    write(source, "rules/team/testing.md")
    write(source, "rules/team/code-review.md")
    write(source, "rules/tech/go/architecture.md")
    write(source, "rules/tech/go/error-handling.md")
    write(source, "rules/tech/go/testing.md")
    write(source, "rules/tech/rust/architecture.md")
    write(source, "rules/tech/rust/error-handling.md")
    write(source, "rules/tech/rust/testing.md")
    write(source, "rules/tech/python/architecture.md")
    write(source, "rules/tech/python/error-handling.md")
    write(source, "rules/tech/python/testing.md")
    write(source, "rules/tech/flutter/architecture.md")
    write(source, "rules/tech/flutter/state-management.md")
    write(source, "rules/tech/react/component-design.md")
    write(source, "rules/tech/react/hooks.md")
    write(source, "skills/task-definition/workflow-strict.yaml", "id: task-definition-strict\n")
    write(source, "skills/task-definition/workflow-adaptive.yaml", "id: task-definition-adaptive\n")
    write(
        source,
        "skills/task-definition/SKILL.md",
        "---\nname: task-definition\ndescription: test skill\n---\n",
    )
    git(["add", "."], source)
    git(["commit", "-m", "initial"], source)
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "clone", "--bare", str(source), str(bare)], check=True, capture_output=True)
    return bare


@dataclass
class Runner:
    home: Path
    project: Path

    def run(self, *args: str) -> int:
        return main(list(args))

    def config(self, remote: Path, ref: str = "main") -> None:
        directory = self.home / ".sek"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "config.toml").write_text(
            f'rules_repo = "{remote}"\nrules_ref = "{ref}"\n', encoding="utf-8"
        )


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    home = tmp_path / "home"
    home.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SEK_RULES_REPO", raising=False)
    monkeypatch.delenv("SEK_RULES_REF", raising=False)
    monkeypatch.chdir(project)
    return Runner(home=home, project=project)
