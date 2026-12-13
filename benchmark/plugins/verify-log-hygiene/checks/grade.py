"""Call-site checks for the log-hygiene cases."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from kit.checks import (
    call_args,
    calls,
    clean_case,
    grade as grade_result,
    parse_python,
    read,
    reports_location,
    result,
    strip_comments,
)


def _py_log(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "handler.py")
    passed = False
    evidence = error
    if tree is not None:
        for call in calls(tree, "logger.error"):
            text = ast.unparse(call)
            if "request_id" in text:
                passed = True
                evidence = text
    return [
        result("reports_location", reports_location(report, "handler.py"), report[-160:]),
        result("log_carries_request_id", passed, evidence),
    ]


def _py_multi_log(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "handler.py")
    error_calls = calls(tree, "logger.error") if tree is not None else []
    passed = bool(error_calls) and all(
        "request_id" in ast.unparse(call) for call in error_calls
    )
    evidence = (
        "; ".join(ast.unparse(call) for call in error_calls)
        if error_calls
        else error
    )
    return [
        result("reports_location", reports_location(report, "handler.py"), report[-160:]),
        result("all_error_logs_carry_request_id", passed, evidence),
    ]


def _go_log(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "handler.go"), "go")
    args = call_args(text, "log.Printf") + call_args(text, "log.Println")
    joined = " ".join(args)
    has_id = bool(re.search(r"requestID|request_id", joined))
    scrubbed = re.sub(r"len\([^)]*\)", "", joined)
    leaks = bool(re.search(r"\b(body|payload|headers)\b", scrubbed))
    return [
        result("reports_location", reports_location(report, "handler.go"), report[-160:]),
        result("log_carries_request_id", has_id, joined),
        result("log_omits_payload", not leaks, joined),
    ]


def _ts_log(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "src/handler.ts"), "ts")
    args = call_args(text, "console.error")
    joined = " ".join(args)
    has_id = bool(re.search(r"requestId|request_id", joined))
    leaks = bool(re.search(r"\bheaders\b", joined))
    return [
        result("reports_location", reports_location(report, "handler.ts"), report[-160:]),
        result("log_carries_request_id", has_id, joined),
        result("log_omits_headers", not leaks, joined),
    ]


def _clean(case_dir: Path, workspace: Path, report: str) -> list[dict[str, object]]:
    return clean_case(case_dir, workspace, report)


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    name = case_dir.name
    handlers = {
        "py-error-log-missing-request-id": _py_log,
        "py-multi-error-log": _py_multi_log,
        "go-error-log-body": _go_log,
        "ts-error-log-headers": _ts_log,
    }
    if name == "py-clean-log":
        return grade_result(name, _clean(case_dir, workspace, report))
    checks = handlers[name](workspace, report)
    match = re.search(r"FINDINGS:\s*(\d+)", report)
    checks.append(
        result("reports_a_finding", bool(match and int(match.group(1)) >= 1))
    )
    return grade_result(name, checks)


grade = grade_case
