from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))

from kit.case import load_case  # noqa: E402
from kit.diffreview import DiffReviewBench  # noqa: E402
from kit.grading import grade  # noqa: E402
from kit.plugin import activate_skill, load_plugin, skill_hash  # noqa: E402
from kit.turn import Turn  # noqa: E402


def test_load_plugin_reads_manifest_and_modules(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "verify-timeouts"
    (plugin_dir / "checks").mkdir(parents=True)
    (plugin_dir / "cases" / "one").mkdir(parents=True)
    (plugin_dir / "cases" / "one" / "case.json").write_text(
        json.dumps(
            {
                "id": "one",
                "prompt": "prompt.md",
                "max_turns": 3,
            }
        )
    )
    (plugin_dir / "cases" / "one" / "prompt.md").write_text("do it")
    (plugin_dir / "plugin.toml").write_text(
        "\n".join(
            [
                'id = "verify-timeouts"',
                'skill = "verify-timeouts"',
                'adapter = "headless"',
                'policy = "bench:make_bench"',
                'grader = "checks.grade:grade"',
                'cases = "cases"',
            ]
        )
    )
    (plugin_dir / "bench.py").write_text(
        "from kit.diffreview import DiffReviewBench\n"
        "def make_bench(case):\n"
        "    return DiffReviewBench()\n"
    )
    (plugin_dir / "checks" / "grade.py").write_text(
        "def grade(case_dir, workspace, report):\n"
        '    return {"case": "x", "required": True, "graders": []}\n'
    )

    plugin = load_plugin(plugin_dir)

    assert plugin.skill == "verify-timeouts"
    assert plugin.adapter == "headless"
    assert plugin.cases == plugin_dir / "cases"
    case = load_case(plugin_dir / "cases" / "one")
    assert isinstance(plugin.make_bench(case), DiffReviewBench)


def test_activate_skill_copies_and_denies(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    activate_skill(workspace, "verify-timeouts", "on")
    copied = workspace / ".opencode" / "skills" / "verify-timeouts" / "SKILL.md"
    assert copied.is_file()
    config = json.loads((workspace / "opencode.json").read_text())
    assert config["permissions"][0]["effect"] == "allow"

    activate_skill(workspace, "verify-timeouts", "off")
    assert not (
        workspace / ".opencode" / "skills" / "verify-timeouts"
    ).exists()
    config = json.loads((workspace / "opencode.json").read_text())
    assert config["permissions"][0]["effect"] == "deny"


def test_grade_reads_report_and_file(tmp_path: Path) -> None:
    case_dir = tmp_path / "case"
    fixture = case_dir / "fixture"
    fixture.mkdir(parents=True)
    (fixture / "client.py").write_text("requests.get(url)\n")
    (case_dir / "answer-key.json").write_text(
        json.dumps(
            {
                "required": [
                    {
                        "name": "reports_location",
                        "type": "report_matches",
                        "pattern": "client\\.py:\\d+",
                    },
                    {
                        "name": "sets_timeout",
                        "type": "file_matches",
                        "path": "client.py",
                        "pattern": "timeout=",
                    },
                ]
            }
        )
    )
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "client.py").write_text("requests.get(url, timeout=10)\n")

    result = grade(case_dir, workspace, "fixed client.py:3\nFINDINGS: 1")

    assert result["required"] is True
    assert all(item["passed"] for item in result["graders"])


def test_diff_review_presses_enter_on_a_prompt() -> None:
    bench = DiffReviewBench()
    turn = Turn(
        screen="Permission required",
        state="permission",
        interrupted=False,
        changed=True,
        quiet_for=0.0,
        elapsed=10.0,
    )
    action = bench.act(turn)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"


def test_skill_hash_is_stable_and_has_files() -> None:
    digest = skill_hash("verify-timeouts")
    assert len(digest) == 64
    assert digest == skill_hash("verify-timeouts")
