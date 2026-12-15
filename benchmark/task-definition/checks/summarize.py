# /// script
# requires-python = ">=3.11"
# ///
"""Build one summary.json from a batch of graded task-definition runs.

    uv run benchmark/task-definition/checks/summarize.py \
        --batch benchmark/task-definition/reports/batch-2026-12-14-0900

The summary reports pass counts and Wilson intervals per dimension. It never
averages facts and issues together, never turns a clean case into 0.0, and
never reports a number whose denominator is zero.

Exit code 0 when the batch has at least one case, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def run_dirs(case_dir: Path) -> list[Path]:
    repeats = sorted(path for path in case_dir.glob("run-*") if path.is_dir())
    if repeats:
        return repeats
    return [case_dir] if (case_dir / "summary.json").is_file() else []


def one_or_many(values: set[str]) -> str | list[str]:
    ordered = sorted(value for value in values if value)
    if not ordered:
        return ""
    return ordered[0] if len(ordered) == 1 else ordered


def as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item]
    return [str(value)] if value else []


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """Wilson 95% interval for a binomial proportion."""
    if n <= 0:
        return None
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denominator
    return [round(max(0.0, centre - margin), 3), round(min(1.0, centre + margin), 3)]


def aggregate(items: list[bool]) -> dict:
    n = len(items)
    k = sum(1 for item in items if item)
    return {
        "pass": k,
        "n": n,
        "rate": round(k / n, 3) if n else None,
        "ci95": wilson(k, n),
    }


def grade_checks(grade: dict) -> list[dict]:
    """Read the atomic checks, or adapt a pre-2026-12-14 grade."""
    checks = grade.get("checks")
    if isinstance(checks, list) and checks:
        return [item for item in checks if isinstance(item, dict)]
    legacy: list[dict] = []
    protocol = grade.get("protocol", {})
    if protocol:
        legacy.append(
            {
                "id": "P1",
                "dimension": "protocol",
                "applicable": True,
                "pass": bool(protocol.get("ok")),
                "evidence": "; ".join(protocol.get("problems", [])),
            }
        )
    coverage = grade.get("coverage", {})
    if coverage:
        legacy.append(
            {
                "id": "C-REQ",
                "dimension": "coverage",
                "applicable": True,
                "pass": coverage.get("ratio", 0) == 1,
                "evidence": "",
            }
        )
    recall = grade.get("recall", {})
    for fact in recall.get("facts", []):
        legacy.append(
            {
                "id": f"F-{fact.get('id')}",
                "dimension": "fact",
                "applicable": True,
                "pass": bool(fact.get("matched")),
                "evidence": "",
            }
        )
    for issue in recall.get("issues", []):
        legacy.append(
            {
                "id": f"I-{issue.get('id')}",
                "dimension": "issue",
                "applicable": True,
                "pass": bool(issue.get("matched")),
                "evidence": "",
            }
        )
    hygiene = grade.get("hygiene", {})
    if hygiene:
        legacy.append(
            {
                "id": "H1",
                "dimension": "hygiene",
                "applicable": True,
                "pass": bool(hygiene.get("ok")),
                "evidence": "",
            }
        )
    changes = grade.get("product_changes", {})
    if changes.get("applicable"):
        legacy.append(
            {
                "id": "D1",
                "dimension": "product",
                "applicable": True,
                "pass": bool(changes.get("ok")),
                "evidence": "",
            }
        )
    return legacy


DIMENSIONS = (
    "protocol",
    "coverage",
    "fact",
    "issue",
    "stage-issue",
    "question",
    "hygiene",
    "product",
    "false-positive",
    "dryrun",
)

# A gate moves a change; a report is read by a human. Facts and issues stay
# report-only until the answer keys carry exact quotes and a human has checked
# twenty findings. See the v0.6 plan.
GATES = {
    "protocol": True,
    "coverage": True,
    "fact": False,
    "issue": False,
    "stage-issue": False,
    "question": False,
    "hygiene": False,
    "product": True,
    "false-positive": False,
    "dryrun": False,
}


def run_checks(directory: Path) -> list[dict]:
    checks = grade_checks(read_json(directory / "grade.json"))
    dryrun = read_json(directory / "dryrun.json")
    if dryrun:
        checks.append(
            {
                "id": "DR1",
                "dimension": "dryrun",
                "applicable": True,
                "pass": bool(dryrun.get("pass")),
                "evidence": f"{dryrun.get('open_questions', 0)} open questions",
            }
        )
    return checks


def summarize_case(case_dir: Path) -> dict | None:
    runs = run_dirs(case_dir)
    if not runs:
        return None

    elapsed: list[float] = []
    reasons: list[str] = []
    models: set[str] = set()
    skills: set[str] = set()
    arms: set[str] = set()
    done = 0
    valid = 0
    invalid_done = 0
    checks: list[dict] = []

    for directory in runs:
        summary = read_json(directory / "summary.json")
        grade = read_json(directory / "grade.json")
        if summary:
            if summary.get("done"):
                done += 1
            if summary.get("invalid_done"):
                invalid_done += 1
            if summary.get("reason"):
                reasons.append(str(summary["reason"]))
            if isinstance(summary.get("elapsed_seconds"), (int, float)):
                elapsed.append(float(summary["elapsed_seconds"]))
            model = summary.get("model_id") or summary.get("model")
            if model:
                models.add(str(model))
            if summary.get("skill_sha256"):
                skills.add(str(summary["skill_sha256"]))
            if summary.get("arm"):
                arms.add(str(summary["arm"]))
        if grade:
            if grade.get("protocol", {}).get("ok"):
                valid += 1
            checks.extend(run_checks(directory))

    by_dimension: dict[str, dict] = {}
    for dimension in DIMENSIONS:
        items = [
            bool(item.get("pass"))
            for item in checks
            if item.get("applicable", True) and item.get("dimension") == dimension
        ]
        if items:
            by_dimension[dimension] = aggregate(items)

    return {
        "id": case_dir.name,
        "runs": len(runs),
        "done": done,
        "valid": valid,
        "invalid_done": invalid_done,
        "reason": sorted(set(reasons)),
        "elapsed_median": round(statistics.median(elapsed), 1) if elapsed else None,
        "model": one_or_many(models),
        "skill_sha256": one_or_many(skills),
        "arm": one_or_many(arms),
        "metrics": by_dimension,
    }


def case_dirs(root: Path) -> list[Path]:
    if (root / "workspace").is_dir() or any(root.glob("run-*/workspace")):
        return [root]
    return [
        path
        for path in sorted(root.iterdir())
        if path.is_dir() and not path.name.startswith("batch-")
    ]


def summarize(batch_dir: Path) -> dict:
    cases = []
    for case_dir in case_dirs(batch_dir):
        result = summarize_case(case_dir)
        if result is not None:
            cases.append(result)

    all_checks: list[dict] = []
    for case_dir in case_dirs(batch_dir):
        for directory in run_dirs(case_dir):
            all_checks.extend(run_checks(directory))

    metrics: dict[str, dict] = {}
    for dimension in DIMENSIONS:
        items = [
            bool(item.get("pass"))
            for item in all_checks
            if item.get("applicable", True) and item.get("dimension") == dimension
        ]
        metrics[dimension] = aggregate(items)

    elapsed = [case["elapsed_median"] for case in cases if case["elapsed_median"]]
    skills = {
        item for case in cases for item in as_list(case["skill_sha256"])
    }
    models = {item for case in cases for item in as_list(case["model"])}
    arms = {item for case in cases for item in as_list(case["arm"])}
    runs = sum(case["runs"] for case in cases)
    done = sum(case["done"] for case in cases)
    valid = sum(case["valid"] for case in cases)

    return {
        "schema": 2,
        "batch": batch_dir.name,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": one_or_many(models),
        "skill_sha256": one_or_many(skills),
        "arm": one_or_many(arms),
        "cases": len(cases),
        "runs": runs,
        "runs_per_case": max((case["runs"] for case in cases), default=0),
        "done_runs": done,
        "valid_runs": valid,
        "invalid_done_runs": sum(case["invalid_done"] for case in cases),
        "gates": GATES,
        "metrics": metrics,
        "elapsed": {
            "median": round(statistics.median(elapsed), 1) if elapsed else None,
            "min": round(min(elapsed), 1) if elapsed else None,
            "max": round(max(elapsed), 1) if elapsed else None,
            "n": len(elapsed),
        },
        "case_detail": cases,
    }


def cell(metric: dict | None) -> str:
    if not metric or not metric.get("n"):
        return "n/a"
    interval = metric.get("ci95")
    interval_text = (
        f" [{interval[0]:.2f}, {interval[1]:.2f}]" if interval else ""
    )
    return f"{metric['pass']}/{metric['n']} ({metric['rate']:.2f}){interval_text}"


def markdown(summary: dict) -> str:
    lines = [
        f"# Batch: {summary['batch']}",
        "",
        f"- Cases: {summary['cases']}",
        f"- Runs: {summary['runs']} ({summary['runs_per_case']} per case)",
        f"- Done: {summary['done_runs']}/{summary['runs']}",
        f"- Valid (protocol): {summary['valid_runs']}/{summary['runs']}",
        f"- Invalid done: {summary['invalid_done_runs']}",
        f"- Skill: {', '.join(as_list(summary['skill_sha256'])) or 'unknown'}",
        f"- Model: {', '.join(as_list(summary['model'])) or 'unknown'}",
        f"- Arm: {', '.join(as_list(summary['arm'])) or 'unknown'}",
        "",
        "| Dimension | Mode | Pass | n | Rate | 95% CI |",
        "|---|---|---:|---:|---:|---|",
    ]
    for dimension, metric in summary["metrics"].items():
        if not metric.get("n"):
            continue
        interval = metric.get("ci95") or [0, 0]
        mode = "gate" if summary["gates"].get(dimension) else "report"
        lines.append(
            f"| {dimension} | {mode} | {metric['pass']} | {metric['n']} | "
            f"{metric['rate']:.3f} | [{interval[0]:.2f}, {interval[1]:.2f}] |"
        )
    lines += [
        "",
        "| Case | Done | Valid | Protocol | Facts | Issues | Questions | Median s |",
        "|---|---:|---:|---|---|---|---|---:|",
    ]
    for case in summary["case_detail"]:
        metrics = case["metrics"]
        lines.append(
            f"| `{case['id']}` | {case['done']}/{case['runs']} | "
            f"{case['valid']}/{case['runs']} | "
            f"{cell(metrics.get('protocol'))} | "
            f"{cell(metrics.get('fact'))} | "
            f"{cell(metrics.get('issue'))} | "
            f"{cell(metrics.get('question'))} | "
            f"{case['elapsed_median'] if case['elapsed_median'] else 'n/a'} |"
        )
    elapsed = summary["elapsed"]
    lines += [
        "",
        f"Elapsed: median {elapsed['median']} s, min {elapsed['min']}, "
        f"max {elapsed['max']} (n={elapsed['n']})",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True, type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()

    if not args.batch.is_dir():
        print(f"not a directory: {args.batch}", file=sys.stderr)
        return 1

    summary = summarize(args.batch)
    if not summary["cases"]:
        print(f"no graded runs under {args.batch}", file=sys.stderr)
        return 1

    text = json.dumps(summary, indent=2) + "\n"
    target = args.json or args.batch / "summary.json"
    target.write_text(text, encoding="utf-8")
    report = markdown(summary)
    if args.markdown:
        args.markdown.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
