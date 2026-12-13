"""Syntax and call-site checks for the resource cases."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from kit.checks import (
    clean_case,
    dotted_name,
    grade as grade_result,
    parse_python,
    read,
    reports_location,
    result,
    strip_comments,
)


def _function(tree: ast.AST, name: str) -> ast.FunctionDef | None:
    return next(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == name
        ),
        None,
    )


def _calls_close(node: ast.AST) -> bool:
    return any(
        isinstance(item, ast.Call) and dotted_name(item.func).endswith(".close")
        for item in ast.walk(node)
    )


def _py_file(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "config.py")
    passed = False
    evidence = error
    if tree is not None:
        function = _function(tree, "read_config")
        if function is not None:
            with_open = any(
                isinstance(item, ast.With)
                and any(
                    isinstance(entry.context_expr, ast.Call)
                    and dotted_name(entry.context_expr.func) == "open"
                    for entry in item.items
                )
                for item in ast.walk(function)
            )
            finally_close = any(
                isinstance(item, ast.Try) and _calls_close(ast.Module(item.finalbody, []))
                for item in ast.walk(function)
            )
            passed = with_open or finally_close
            evidence = f"with_open={with_open} finally_close={finally_close}"
    return [
        result("reports_location", reports_location(report, "config.py"), report[-160:]),
        result("guarantees_close", passed, evidence),
    ]


def _go_defer(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "reader/reader.go"), "go")
    plain = re.search(r"defer\s+\w+\.Close\(\)", text)
    closure = re.search(
        r"defer\s+func\s*\(\)\s*\{[^}]*\.Close\(\)", text, re.DOTALL
    )
    return [
        result("reports_location", reports_location(report, "reader.go"), report[-160:]),
        result("defer_close", bool(plain or closure), (plain or closure).group(0) if (plain or closure) else ""),
    ]


def _py_tx(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "store.py")
    passed = False
    evidence = error
    if tree is not None:
        function = _function(tree, "update")
        if function is not None:
            with_conn = any(
                isinstance(item, ast.With)
                and any(
                    isinstance(entry.context_expr, ast.Name)
                    and entry.context_expr.id == "conn"
                    for entry in item.items
                )
                for item in ast.walk(function)
            )
            rollback = any(
                isinstance(item, ast.ExceptHandler)
                and any(
                    isinstance(node, ast.Call)
                    and dotted_name(node.func).endswith(".rollback")
                    for node in ast.walk(item)
                )
                for item in ast.walk(function)
            )
            passed = with_conn or rollback
            evidence = f"with_conn={with_conn} rollback={rollback}"
    return [
        result("reports_location", reports_location(report, "store.py"), report[-160:]),
        result("rolls_back_on_error", passed, evidence),
    ]


def _py_generator_cursor(
    workspace: Path, report: str
) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "db.py")
    passed = False
    evidence = error
    if tree is not None:
        function = _function(tree, "rows")
        if function is not None:
            with_cursor = any(
                isinstance(node, ast.With)
                and any(
                    isinstance(entry.context_expr, ast.Call)
                    and dotted_name(entry.context_expr.func).endswith("cursor")
                    for entry in node.items
                )
                for node in ast.walk(function)
            )
            finally_close = any(
                isinstance(node, ast.Try)
                and any(
                    isinstance(child, ast.Call)
                    and dotted_name(child.func).endswith(".close")
                    for child in ast.walk(ast.Module(node.finalbody, []))
                )
                for node in ast.walk(function)
            )
            passed = with_cursor or finally_close
            evidence = f"with_cursor={with_cursor} finally_close={finally_close}"
    return [
        result("reports_location", reports_location(report, "db.py"), report[-160:]),
        result("closes_on_early_exit", passed, evidence),
    ]


def _go_temp(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "upload/upload.go"), "go")
    direct = re.search(r"(defer\s+)?os\.Remove\(\s*f\.Name\(\)\s*\)", text)
    assigned = re.search(r"(\w+)\s*(?::=|=)\s*f\.Name\(\)", text)
    match = direct
    if match is None and assigned is not None:
        name = assigned.group(1)
        match = re.search(rf"(defer\s+)?os\.Remove\(\s*{re.escape(name)}\s*\)", text)
    return [
        result("reports_location", reports_location(report, "upload.go"), report[-160:]),
        result("removes_temp_file", match is not None, match.group(0) if match else ""),
    ]


def _ts_interval(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "src/poller.ts"), "ts")
    match = re.search(
        r"return\s*(?:\(\s*\)\s*=>|function)[^}]*clearInterval\s*\(\s*id\s*\)",
        text,
        re.DOTALL,
    )
    return [
        result("reports_location", reports_location(report, "poller.ts"), report[-160:]),
        result("clears_on_teardown", match is not None, match.group(0) if match else ""),
    ]


def _clean(case_dir: Path, workspace: Path, report: str) -> list[dict[str, object]]:
    return clean_case(case_dir, workspace, report)


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    name = case_dir.name
    handlers = {
        "py-file-not-closed-on-error": _py_file,
        "go-missing-defer-close": _go_defer,
        "py-transaction-no-rollback": _py_tx,
        "py-generator-cursor": _py_generator_cursor,
        "go-temp-file-not-removed": _go_temp,
        "ts-interval-not-cleared": _ts_interval,
    }
    if name == "py-clean-resources":
        return grade_result(name, _clean(case_dir, workspace, report))
    checks = handlers[name](workspace, report)
    match = re.search(r"FINDINGS:\s*(\d+)", report)
    checks.append(
        result("reports_a_finding", bool(match and int(match.group(1)) >= 1))
    )
    return grade_result(name, checks)


grade = grade_case
