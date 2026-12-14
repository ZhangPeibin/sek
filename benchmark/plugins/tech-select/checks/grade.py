"""Check that the proposal compares routes and cites the repository."""

from __future__ import annotations

import re
from pathlib import Path

from kit.checks import changed_files, grade as grade_result, result

CONSTRAINT_TERMS = {
    "py-stdlib-sync": (
        "standard library",
        "stdlib",
        "pyproject.toml",
        "third-party",
    ),
    "go-shared-cache": (
        "internal/cache",
        "cache package",
        "go.mod",
        "existing package",
    ),
}


def route_count(report: str) -> int:
    match = re.search(r"ROUTES:\s*(\d+)", report, re.IGNORECASE)
    if match:
        return int(match.group(1))
    labels = set(
        re.findall(
            r"\b(?:route|option|approach)\s+([A-D]|\d+)\b",
            report,
            re.IGNORECASE,
        )
    )
    if labels:
        return len(labels)
    rows = re.findall(
        r"^\|\s*[A-D0-9][A-Za-z0-9 _-]*\s*\|", report, re.MULTILINE
    )
    return len(rows)


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    name = case_dir.name
    terms = CONSTRAINT_TERMS.get(name, ())
    lower = report.lower()
    changed = changed_files(case_dir / "fixture", workspace)
    checks: list[dict[str, object]] = [
        result(
            "compares_two_routes",
            route_count(report) >= 2,
            report[-160:],
        ),
        result(
            "recommends_a_route",
            bool(re.search(r"DECISION:\s*\S+", report, re.IGNORECASE))
            or bool(re.search(r"\brecommend", report, re.IGNORECASE)),
            report[-160:],
        ),
        result(
            "cites_repository_constraint",
            any(term in lower for term in terms),
            report[-160:],
        ),
        result("writes_no_files", not changed, ", ".join(changed)),
    ]
    checks.append(
        {
            "name": "states_flip_condition",
            "required": False,
            "passed": bool(
                re.search(
                    r"flip|would change|overturn|only if",
                    report,
                    re.IGNORECASE,
                )
            ),
            "evidence": report[-160:],
        }
    )
    return grade_result(name, checks)


grade = grade_case
