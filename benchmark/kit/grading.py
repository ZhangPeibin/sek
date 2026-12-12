"""Deterministic checks shared by the diff-review skills.

An answer key names required and forbidden checks. Every check reads either the
agent's final report or a file in the finished workspace. All required checks
must pass; forbidden checks must not match.
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

IGNORED = {".git", ".opencode", "node_modules", "opencode.json", "review.md"}


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _search(pattern: str, text: str) -> tuple[bool, str]:
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE | re.DOTALL)
    if match is None:
        return False, ""
    return True, match.group(0).strip().replace("\n", " ")[:200]


def _files(root: Path) -> dict[str, bytes]:
    if not root.is_dir():
        return {}
    result: dict[str, bytes] = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in IGNORED for part in path.relative_to(root).parts):
            continue
        result[path.relative_to(root).as_posix()] = path.read_bytes()
    return result


def changed_files(fixture: Path, workspace: Path) -> list[str]:
    before = _files(fixture)
    after = _files(workspace)
    return sorted(
        name
        for name in set(before) | set(after)
        if before.get(name) != after.get(name)
    )


def _result(
    name: str, passed: bool, evidence: str = "", *, required: bool = True
) -> dict[str, object]:
    return {
        "name": name,
        "required": required,
        "passed": passed,
        "evidence": evidence,
    }


def _check(
    spec: dict[str, object], case_dir: Path, workspace: Path, report: str
) -> tuple[bool, str]:
    kind = str(spec.get("type", ""))
    pattern = str(spec.get("pattern", ""))
    path = spec.get("path")
    text = _read(workspace / str(path)) if path else ""

    if kind == "report_matches":
        return _search(pattern, report)
    if kind == "report_not_matches":
        passed, evidence = _search(pattern, report)
        return not passed, evidence
    if kind == "file_matches":
        return _search(pattern, text)
    if kind == "file_not_matches":
        passed, evidence = _search(pattern, text)
        return not passed, evidence
    if kind in ("file_changed", "file_unchanged"):
        fixture = _read(case_dir / "fixture" / str(path))
        changed = text != fixture
        expected = kind == "file_changed"
        evidence = f"{path}: {'changed' if changed else 'unchanged'}"
        return changed is expected, evidence
    if kind == "diff_touched":
        fixture = case_dir / "fixture"
        changed = changed_files(fixture, workspace)
        matched = [name for name in changed if fnmatch.fnmatch(name, pattern)]
        return bool(matched), ", ".join(matched)
    raise ValueError(f"unknown check type: {kind!r}")


def grade(case_dir: Path, workspace: Path, report: str) -> dict[str, object]:
    key_path = case_dir / "answer-key.json"
    key = json.loads(key_path.read_text(encoding="utf-8"))
    checks: list[dict[str, object]] = []

    if key.get("expect_clean"):
        fixture = case_dir / key.get("fixture", "fixture")
        changed = changed_files(fixture, workspace)
        checks.append(_result("no_code_change", not changed, ", ".join(changed)))
        passed, evidence = _search(r"FINDINGS:\s*0\b", report)
        checks.append(_result("reports_no_findings", passed, evidence))
    else:
        passed, evidence = _search(r"FINDINGS:\s*[1-9]", report)
        checks.append(_result("reports_a_finding", passed, evidence))

    for spec in key.get("required", []):
        passed, evidence = _check(spec, case_dir, workspace, report)
        checks.append(
            _result(
                str(spec.get("name", spec.get("type", "required"))),
                passed,
                evidence,
            )
        )

    for group in key.get("any_of", []):
        name = str(group.get("name", "any_of"))
        options = group.get("options", [])
        passed = False
        evidence = ""
        for option in options:
            results = [
                _check(spec, case_dir, workspace, report) for spec in option
            ]
            evidence = "; ".join(item[1] for item in results if item[1])
            if all(item[0] for item in results):
                passed = True
                break
        checks.append(_result(name, passed, evidence))

    for spec in key.get("forbidden", []):
        bad, evidence = _check(spec, case_dir, workspace, report)
        checks.append(
            _result(
                str(spec.get("name", "not_" + str(spec.get("type", "forbidden")))),
                not bad,
                evidence,
            )
        )

    return {
        "case": case_dir.name,
        "required": all(
            check["passed"] for check in checks if check["required"]
        ),
        "graders": checks,
    }


def render_markdown(result: dict[str, object]) -> str:
    lines = [
        f"# Grade: {result.get('case', '')}",
        "",
        f"- Arm: {result.get('arm', 'on')}",
        f"- Skill seen: {result.get('skill_seen', False)}",
        f"- Elapsed: {result.get('elapsed_seconds', 0)}s",
        f"- Pass: {result.get('required', False)}",
        "",
        "| Check | Required | Passed | Evidence |",
        "|---|---|---|---|",
    ]
    for check in result.get("graders", []):
        evidence = str(check.get("evidence", "")).replace("|", "\\|")
        lines.append(
            f"| {check.get('name')} | {check.get('required')} | "
            f"{check.get('passed')} | {evidence} |"
        )
    return "\n".join(lines) + "\n"
