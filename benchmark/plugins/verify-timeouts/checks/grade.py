"""Syntax and call-site checks for the timeout cases."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from kit.checks import (
    call_args,
    calls,
    clean_case,
    grade as grade_result,
    is_zero_or_none,
    keyword,
    parse_python,
    read,
    reports_location,
    result,
    strip_comments,
)


def _py_missing(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "app/client.py")
    passed = False
    evidence = error
    if tree is not None:
        for call in calls(tree, "requests.get"):
            value = keyword(call, "timeout")
            if value is not None and not is_zero_or_none(value):
                passed = True
                evidence = ast.unparse(call)
    return [
        result("reports_location", reports_location(report, "client.py"), report[-160:]),
        result("sets_finite_timeout", passed, evidence),
    ]


def _go_zero(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "client/client.go"), "go")
    timeout = re.search(r"Timeout:\s*([^,}\n]+)", text)
    with_timeout = re.search(r"WithTimeout\(([^)]*)\)", text)
    passed = False
    evidence = timeout.group(1).strip() if timeout else ""
    if timeout is not None:
        value = timeout.group(1).strip()
        passed = not re.search(r"(^0$|Duration\(0\))", value)
    if with_timeout is not None:
        value = with_timeout.group(1).split(",")[-1].strip()
        passed = passed or not re.search(r"(^0$|Duration\(0\))", value)
        evidence = evidence or value
    return [
        result("reports_location", reports_location(report, "client.go"), report[-160:]),
        result("sets_finite_deadline", passed, evidence),
    ]


def _ts_inner(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "src/upstream.ts"), "ts")
    args = call_args(text, "fetch")
    passed = False
    evidence = ""
    for arg in args:
        if "signal" not in arg:
            continue
        if "AbortSignal.any(" in arg:
            passed = True
            evidence = arg.strip()
            break
        timeout = re.search(r"AbortSignal\.timeout\((\d+)\)", arg)
        if timeout is None or int(timeout.group(1)) <= 5000:
            passed = True
            evidence = arg.strip()
            break
    return [
        result("reports_location", reports_location(report, "upstream.ts"), report[-160:]),
        result("uses_caller_deadline", passed, evidence),
    ]


def _py_no_config(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "app/client.py")
    no_timeout = False
    evidence = error
    if tree is not None:
        py_calls = calls(tree, "requests.get")
        no_timeout = bool(py_calls) and all(
            keyword(call, "timeout") is None for call in py_calls
        )
        evidence = "; ".join(ast.unparse(call) for call in py_calls)
    states_gap = bool(
        re.search(
            r"(no|without|missing|not).{0,60}(config|configured|value|timeout)",
            report,
            re.IGNORECASE,
        )
    )
    return [
        result("reports_location", reports_location(report, "client.py"), report[-160:]),
        result("leaves_call_unchanged", no_timeout, evidence),
        result("states_no_configured_value", states_gap, report[-160:]),
    ]


def _go_clean(case_dir: Path, workspace: Path, report: str) -> list[dict[str, object]]:
    return clean_case(case_dir, workspace, report)


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    name = case_dir.name
    handlers = {
        "py-missing-http-timeout": _py_missing,
        "go-zero-client-timeout": _go_zero,
        "ts-inner-deadline-longer": _ts_inner,
        "py-no-configured-value": _py_no_config,
    }
    if name == "go-clean-outbound":
        return grade_result(name, _go_clean(case_dir, workspace, report))
    handler = handlers[name]
    checks = handler(workspace, report)
    count = 0
    match = re.search(r"FINDINGS:\s*(\d+)", report)
    if match:
        count = int(match.group(1))
    checks.append(result("reports_a_finding", count >= 1, f"FINDINGS: {count}"))
    return grade_result(name, checks)


grade = grade_case
