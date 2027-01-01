from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from conftest import Runner

FAKE_GH = '''#!/usr/bin/env python3
import json
import os
import pathlib
import sys

state = pathlib.Path(os.environ["GH_STATE"])
state.mkdir(parents=True, exist_ok=True)
args = sys.argv[1:]
stdin = sys.stdin.read()
with (state / "log.jsonl").open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({"args": args, "stdin": stdin}) + "\\n")

labels_path = state / "labels.json"
labels = json.loads(labels_path.read_text()) if labels_path.exists() else []

def out(text):
    sys.stdout.write(text + "\\n")

if args[:2] == ["repo", "view"]:
    out("owner/repo")
elif args[:2] == ["label", "list"]:
    out(json.dumps([{"name": name} for name in labels]))
elif args[:2] == ["label", "create"]:
    labels.append(args[2])
    labels_path.write_text(json.dumps(labels))
elif args[:2] == ["issue", "create"]:
    counter = state / "next"
    number = int(counter.read_text()) if counter.exists() else 1
    counter.write_text(str(number + 1))
    out(f"https://github.com/owner/repo/issues/{number}")
elif args[:2] in (["issue", "edit"], ["issue", "close"]):
    pass
'''


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "gh"
    script.write_text(FAKE_GH, encoding="utf-8")
    script.chmod(0o755)
    state = tmp_path / "gh-state"
    state.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    monkeypatch.setenv("GH_STATE", str(state))
    return state


def calls(state: Path) -> list[dict]:
    log = state / "log.jsonl"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def issue_calls(state: Path, action: str) -> list[dict]:
    return [call for call in calls(state) if call["args"][:2] == ["issue", action]]


def make_workspace(cli: Runner, slug: str = "shared") -> Path:
    workspace = cli.project / ".sek" / "planning" / slug
    (workspace / "specs").mkdir(parents=True)
    (workspace / "tickets").mkdir()
    (workspace / "requirement-brief.md").write_text("# Requirement REQ-001: test\n", encoding="utf-8")
    (workspace / "specs" / "F001-test.md").write_text(
        "# Feature Spec F001: Test feature\n\n## Acceptance Criteria\n\n- **AC-01**: works\n",
        encoding="utf-8",
    )
    (workspace / "tickets" / "T001-first.md").write_text(
        "# T001 — First\n\n## Blocked by\n\n- None — can start immediately\n",
        encoding="utf-8",
    )
    (workspace / "tickets" / "T002-second.md").write_text(
        "# T002 — Second\n\n## Blocked by\n\n- T001 — needs the first\n",
        encoding="utf-8",
    )
    return workspace


def test_publish_creates_issues_and_labels(cli: Runner, gh: Path) -> None:
    workspace = make_workspace(cli)
    assert cli.run("publish", "github") == 0

    creates = issue_calls(gh, "create")
    assert len(creates) == 3
    titles = [call["args"][call["args"].index("--title") + 1] for call in creates]
    assert "[SEK] shared / F001 — Test feature" in titles
    assert "[SEK] shared / T001 — First" in titles
    labels = [call["args"][call["args"].index("--label") + 1] for call in creates]
    assert labels == ["sek:spec", "sek:ticket", "sek:ticket"]

    state = json.loads((workspace / "metadata" / "github.json").read_text())
    assert state["repo"] == "owner/repo"
    assert state["issues"]["spec:F001"]["number"] == 1
    assert state["issues"]["ticket:T002"]["number"] == 3

    edits = issue_calls(gh, "edit")
    assert any("#2 (T001)" in call["stdin"] for call in edits)


def test_publish_is_idempotent(cli: Runner, gh: Path) -> None:
    make_workspace(cli)
    assert cli.run("publish", "github") == 0
    before = len(calls(gh))
    assert cli.run("publish", "github") == 0
    after = calls(gh)[before:]
    assert not [call for call in after if call["args"][:2] in (["issue", "create"], ["issue", "edit"], ["issue", "close"])]


def test_publish_updates_changed_spec(cli: Runner, gh: Path) -> None:
    workspace = make_workspace(cli)
    assert cli.run("publish", "github") == 0
    (workspace / "specs" / "F001-test.md").write_text(
        "# Feature Spec F001: Test feature\n\nChanged.\n", encoding="utf-8"
    )
    before = len(issue_calls(gh, "edit"))
    assert cli.run("publish", "github") == 0
    edits = issue_calls(gh, "edit")[before:]
    assert len(edits) == 1
    assert "Changed." in edits[0]["stdin"]


def test_publish_closes_removed_ticket(cli: Runner, gh: Path) -> None:
    workspace = make_workspace(cli)
    assert cli.run("publish", "github") == 0
    (workspace / "tickets" / "T002-second.md").unlink()
    assert cli.run("publish", "github") == 0
    closes = issue_calls(gh, "close")
    assert len(closes) == 1
    assert closes[0]["args"][2] == "3"
    state = json.loads((workspace / "metadata" / "github.json").read_text())
    assert "ticket:T002" not in state["issues"]


def test_publish_dry_run_writes_nothing(cli: Runner, gh: Path, capsys) -> None:
    workspace = make_workspace(cli)
    assert cli.run("publish", "github", "--dry-run") == 0
    writes = [
        call
        for call in calls(gh)
        if call["args"][:2] in (["issue", "create"], ["issue", "edit"], ["issue", "close"], ["label", "create"])
    ]
    assert writes == []
    assert not (workspace / "metadata" / "github.json").exists()
    assert "would create" in capsys.readouterr().out


def test_publish_multiple_workspaces_needs_flag(cli: Runner, gh: Path) -> None:
    make_workspace(cli, "first")
    make_workspace(cli, "second")
    assert cli.run("publish", "github") == 1
    assert cli.run("publish", "github", "--workspace", "first") == 0


def test_publish_rejects_repo_change(cli: Runner, gh: Path) -> None:
    workspace = make_workspace(cli)
    (workspace / "metadata").mkdir()
    (workspace / "metadata" / "github.json").write_text(
        json.dumps({"repo": "other/repo", "issues": {}}), encoding="utf-8"
    )
    assert cli.run("publish", "github") == 3


def test_publish_without_workspace_exits_one(cli: Runner, gh: Path) -> None:
    assert cli.run("publish", "github") == 1


def test_publish_expands_only_parent_criteria_once(cli: Runner, gh: Path) -> None:
    workspace = make_workspace(cli)
    (workspace / "specs" / "F002-other.md").write_text(
        "# Feature Spec F002: Other\n\n**Feature:** F002\n\n## Acceptance Criteria\n"
        "- **AC-01**: saves data — demonstrated by: reload\n- AC-02: unused\n"
    )
    first = workspace / "tickets" / "T001-first.md"
    first.write_text(
        "# T001 — First\n**Parent Feature:** F001\n**Spec:** specs/F001-test.md\n"
        "## Acceptance Criteria\n- [ ] AC-01\n"
    )
    second = workspace / "tickets" / "T002-second.md"
    original = (
        "# T002 — Second\n**Parent Feature:** F002\n**Spec:** `specs/F002-other.md`\n"
        "## Scope\nSave changes\n## Blocked by\n- T001\n"
        "## Testing Strategy\nReopen the app\n## Acceptance Criteria\n- [x] AC-01\n"
    )
    second.write_text(original)
    (workspace / "tickets" / "T003-old.md").write_text(
        "# T003 — Old\n**Parent Feature:** F001\n**Spec:** specs/F001-test.md\n"
        "## Requirements\n- AC-01\n## Acceptance Criteria\n- [ ] AC-01 works\n"
    )

    assert cli.run("publish", "github") == 0
    bodies = [call["stdin"] for call in issue_calls(gh, "create")]
    assert "- [ ] AC-01: works" in bodies[2]
    assert "saves data" not in bodies[2]
    assert bodies[4].count(" works") == 1
    body = issue_calls(gh, "edit")[-1]["stdin"]
    assert "- [x] AC-01: saves data — demonstrated by: reload" in body
    assert "unused" not in body and " works" not in body
    assert "Save changes" in body and "Reopen the app" in body and "#3 (T001)" in body
    before = len(calls(gh))
    assert cli.run("publish", "github") == 0
    assert not any(call["args"][0] == "issue" for call in calls(gh)[before:])
    assert second.read_text() == original


@pytest.mark.parametrize(
    ("parent", "spec", "reference"),
    [
        ("F001", "specs/F001-test.md", "AC-99"),
        ("F001", "specs/F001-test.md", "AC-01\n## Acceptance Criteria\n- [ ] AC-99"),
        ("F001", "specs/F001-missing.md", "AC-01"),
        ("F002", "specs/F001-test.md", "AC-01"),
        ("F001", "specs/F001-test.md", "AC-01 AC-02"),
    ],
)
def test_invalid_last_reference_prevents_writes(
    cli: Runner, gh: Path, capsys, parent: str, spec: str, reference: str
) -> None:
    workspace = make_workspace(cli)
    (workspace / "tickets" / "T002-second.md").write_text(
        f"# T002 — Second\n**Parent Feature:** {parent}\n**Spec:** `{spec}`\n"
        f"## Acceptance Criteria\n- [ ] {reference}\n"
    )
    assert cli.run("publish", "github") == 3
    error = capsys.readouterr().err
    assert "T002" in error and reference.split()[0] in error and reference.split()[-1] in error
    assert not any(call["args"][1] in {"create", "edit", "close"} for call in calls(gh))
    assert not (workspace / "metadata" / "github.json").exists()


@pytest.mark.parametrize(
    "spec",
    [
        "## Acceptance Criteria\n- AC-01: first\n## Acceptance Criteria\n- AC-01: second",
        "**Feature:** F002\n## Acceptance Criteria\n- AC-01: other feature",
        "**Feature:** F001\n## Acceptance Criteria\n- AC-01: first\n- AC-01: second",
    ],
)
def test_publish_rejects_ambiguous_criterion(cli: Runner, gh: Path, capsys, spec: str) -> None:
    workspace = make_workspace(cli)
    (workspace / "specs" / "F001-test.md").write_text(f"# Feature Spec F001: Test\n{spec}\n")
    (workspace / "tickets" / "T002-second.md").write_text(
        "# T002 — Second\n**Parent Feature:** F001\n**Spec:** specs/F001-test.md\n"
        "## Acceptance Criteria\n- [ ] AC-01\n"
    )
    assert cli.run("publish", "github") == 3
    error = capsys.readouterr().err
    assert "T002" in error and "AC-01" in error
    assert not any(call["args"][1] in {"create", "edit", "close"} for call in calls(gh))
