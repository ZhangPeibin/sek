from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark/task-definition"))

from checks.summarize import (  # noqa: E402
    grade_checks,
    markdown,
    summarize,
    wilson,
)


def write_run(
    case_dir: Path,
    index: int,
    *,
    done: bool = True,
    invalid_done: bool = False,
    checks: list[dict] | None = None,
) -> None:
    run = case_dir / f"run-{index}"
    run.mkdir(parents=True)
    (run / "summary.json").write_text(
        json.dumps(
            {
                "done": done,
                "reason": "done" if done else "budget",
                "elapsed_seconds": 10.0 + index,
                "model_id": "pinned/model",
                "skill_sha256": "a" * 64,
                "arm": "on",
                "invalid_done": invalid_done,
            }
        ),
        encoding="utf-8",
    )
    (run / "grade.json").write_text(
        json.dumps({"protocol": {"ok": done}, "checks": checks or []}),
        encoding="utf-8",
    )


def seeded_checks() -> list[dict]:
    return [
        {"id": "P1", "dimension": "protocol", "applicable": True, "pass": True},
        {"id": "F-x", "dimension": "fact", "applicable": True, "pass": True},
        {"id": "I-x", "dimension": "issue", "applicable": True, "pass": False},
        {"id": "Q-x", "dimension": "question", "applicable": True, "pass": True},
    ]


def test_wilson_interval_is_bounded() -> None:
    low, high = wilson(3, 3)
    assert 0.0 <= low <= high <= 1.0
    assert low < 1.0
    assert wilson(0, 0) is None


def test_summary_separates_facts_from_issues_and_keeps_clean_cases_out(
    tmp_path: Path,
) -> None:
    batch = tmp_path / "batch"
    seeded = batch / "case-seeded"
    clean = batch / "case-clean"
    for index in (1, 2, 3):
        write_run(
            seeded,
            index,
            invalid_done=(index == 1),
            checks=seeded_checks(),
        )
        write_run(
            clean,
            index,
            checks=[
                {
                    "id": "P1",
                    "dimension": "protocol",
                    "applicable": True,
                    "pass": True,
                }
            ],
        )

    summary = summarize(batch)

    assert summary["schema"] == 2
    assert summary["runs"] == 6
    assert summary["done_runs"] == 6
    assert summary["valid_runs"] == 6
    assert summary["invalid_done_runs"] == 1
    assert summary["gates"]["protocol"] is True
    assert summary["gates"]["issue"] is False

    assert summary["metrics"]["protocol"]["pass"] == 6
    assert summary["metrics"]["protocol"]["n"] == 6
    assert summary["metrics"]["fact"]["pass"] == 3
    assert summary["metrics"]["fact"]["n"] == 3
    assert summary["metrics"]["issue"]["pass"] == 0
    assert summary["metrics"]["issue"]["n"] == 3
    assert summary["metrics"]["question"]["pass"] == 3

    clean_case = next(
        case for case in summary["case_detail"] if case["id"] == "case-clean"
    )
    assert "fact" not in clean_case["metrics"]
    assert "issue" not in clean_case["metrics"]


def test_markdown_shows_n_a_for_a_dimension_with_no_checks(tmp_path: Path) -> None:
    batch = tmp_path / "batch"
    write_run(batch / "case-clean", 1, checks=[])
    summary = summarize(batch)
    text = markdown(summary)
    assert "| `case-clean`" in text
    assert "n/a" in text


def test_legacy_grade_is_adapted_without_a_checks_list() -> None:
    checks = grade_checks(
        {
            "protocol": {"ok": True, "problems": []},
            "coverage": {"ratio": 1.0},
            "recall": {
                "facts": [{"id": "a", "matched": True}],
                "issues": [{"id": "b", "matched": False}],
            },
            "hygiene": {"ok": True},
            "product_changes": {"applicable": True, "ok": True},
        }
    )
    by_id = {item["id"]: item for item in checks}
    assert by_id["F-a"]["pass"] is True
    assert by_id["I-b"]["pass"] is False
    assert by_id["P1"]["pass"] is True
