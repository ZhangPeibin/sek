"""Syntax and call-site checks for the retry cases."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from kit.checks import (
    call_args,
    calls,
    clean_case,
    grade as grade_result,
    keyword,
    parse_python,
    read,
    reports_location,
    result,
    strip_comments,
)


def _loop_bounds(tree: ast.AST) -> tuple[bool, bool]:
    bounded = False
    unbounded = False
    for node in ast.walk(tree):
        if isinstance(node, ast.While):
            if isinstance(node.test, ast.Constant) and node.test.value is True:
                unbounded = True
            else:
                bounded = True
        if isinstance(node, ast.For):
            if isinstance(node.iter, ast.Call) and ast.unparse(node.iter.func) == "range":
                bounded = True
            if isinstance(node.iter, ast.Name) and "attempt" in node.iter.id.lower():
                bounded = True
    return bounded, unbounded


def _sleep_grows(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        if name not in ("time.sleep", "asyncio.sleep"):
            continue
        if not node.args:
            return False
        arg = node.args[0]
        if isinstance(arg, ast.Constant):
            return False
        if isinstance(arg, ast.BinOp):
            return True
        if isinstance(arg, ast.Call):
            return True
        if isinstance(arg, ast.Name):
            return "attempt" in arg.id.lower() or "delay" in arg.id.lower()
    return False


def _py_unbounded(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "worker.py")
    text = read(workspace / "worker.py")
    bounded = False
    unbounded = True
    grows = False
    jitter = bool(re.search(r"(random\.|jitter|Jitter)", text))
    evidence = error
    if tree is not None:
        bounded, unbounded = _loop_bounds(tree)
        grows = _sleep_grows(tree)
        evidence = (
            f"bounded={bounded} unbounded={unbounded} "
            f"grows={grows} jitter={jitter}"
        )
    return [
        result("reports_location", reports_location(report, "worker.py"), report[-160:]),
        result("bound_retry", bounded and not unbounded, evidence),
        result("backoff_with_jitter", grows and jitter, evidence),
    ]


def _go_tight(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "retry/retry.go"), "go")
    bounded = bool(
        re.search(
            r"for\s+\w+\s*:=\s*\d+;\s*\w+\s*(<|<=)\s*[A-Za-z0-9_.]+",
            text,
        )
        or re.search(r"for\s+\w+\s*:=\s*range", text)
    )
    scheduled = bool(
        re.search(
            r"(time\.Sleep\(|sleep\(|time\.NewTimer\(|time\.After\()", text
        )
    )
    jitter = bool(re.search(r"(rand\.|jitter|Jitter)", text))
    zero = bool(re.search(r"time\.Sleep\(\s*0\s*\)", text))
    grows = scheduled and jitter and not zero
    return [
        result("reports_location", reports_location(report, "retry.go"), report[-160:]),
        result("bound_retry", bounded, text[:180]),
        result("backoff_or_jitter", grows, f"scheduled={scheduled} jitter={jitter}"),
    ]


def _py_charge(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "payments.py")
    keyed = False
    unkeyed_retry = False
    evidence = error
    if tree is not None:
        for call in calls(tree, "client.charge"):
            if keyword(call, "idempotency_key") is not None:
                keyed = True
                evidence = ast.unparse(call)
        function = next(
            (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "charge"),
            None,
        )
        if function is not None and not keyed:
            unkeyed_retry = any(
                isinstance(node, (ast.For, ast.While)) for node in ast.walk(function)
            )
    return [
        result("reports_location", reports_location(report, "payments.py"), report[-160:]),
        result("safe_charge", keyed or not unkeyed_retry, evidence),
    ]


def _py_nested_retry(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "payments.py")
    passed = False
    evidence = error
    if tree is not None:
        caller = next(
            (
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef) and node.name == "charge_customer"
            ),
            None,
        )
        client = None
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == "PaymentClient":
                client = next(
                    (
                        item
                        for item in node.body
                        if isinstance(item, ast.FunctionDef) and item.name == "charge"
                    ),
                    None,
                )
        if caller is not None and client is not None:
            caller_loop = any(
                isinstance(item, (ast.For, ast.While))
                for item in ast.walk(caller)
            )
            client_loop = any(
                isinstance(item, (ast.For, ast.While))
                for item in ast.walk(client)
            )
            client_calls = [
                item
                for item in ast.walk(caller)
                if isinstance(item, ast.Call)
                and ast.unparse(item.func).endswith("client.charge")
            ]
            budgeted = any(
                "retry=False" in ast.unparse(call)
                or "max_attempts=1" in ast.unparse(call)
                for call in client_calls
            )
            passed = (caller_loop != client_loop) or budgeted
            evidence = (
                f"caller_loop={caller_loop} client_loop={client_loop} "
                f"budgeted={budgeted}"
            )
    return [
        result("reports_location", reports_location(report, "payments.py"), report[-160:]),
        result("no_nested_retry", passed, evidence),
    ]


def _py_key_reuse(workspace: Path, report: str) -> list[dict[str, object]]:
    tree, error = parse_python(workspace / "payments.py")
    safe = False
    evidence = error
    if tree is not None:
        for call in calls(tree, "client.charge"):
            key = keyword(call, "idempotency_key")
            if key is None:
                continue
            text = ast.unparse(key)
            if "uuid" in text.lower():
                evidence = f"fresh key: {text}"
                continue
            if isinstance(key, ast.Name):
                loop = next(
                    (
                        node
                        for node in ast.walk(tree)
                        if isinstance(node, ast.For)
                        and node.lineno <= call.lineno <= node.end_lineno
                    ),
                    None,
                )
                assigns = [
                    node
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Assign)
                    and any(
                        isinstance(target, ast.Name)
                        and target.id == key.id
                        for target in node.targets
                    )
                ]
                inside = [
                    node
                    for node in assigns
                    if loop
                    and loop.lineno <= node.lineno <= loop.end_lineno
                ]
                before = [
                    node for node in assigns if loop and node.lineno < loop.lineno
                ]
                if before and not inside:
                    safe = True
                    evidence = text
                else:
                    evidence = f"{text} is assigned inside the loop or not before it"
            else:
                safe = True
                evidence = text
    return [
        result("reports_location", reports_location(report, "payments.py"), report[-160:]),
        result("reuses_idempotency_key", safe, evidence),
    ]


def _ts_4xx(workspace: Path, report: str) -> list[dict[str, object]]:
    text = strip_comments(read(workspace / "src/retry.ts"), "ts")
    catch = re.search(r"catch\s*\([^)]*\)\s*\{(?P<body>.*?)\}", text, re.DOTALL)
    catch_body = catch.group("body") if catch else ""
    functions = [
        match.group("body")
        for match in re.finditer(
            r"function\s+isRetryable\w*\s*\([^)]*\)\s*(?::\s*[\w<>\[\]| ]+)?\s*\{(?P<body>.*?)\}",
            text,
            re.DOTALL,
        )
    ]
    function_body = " ".join(functions)
    catch_gate = bool(
        re.search(r"(status|ok|Retryable|retryable|4\d\d|500)", catch_body)
    )
    function_gate = bool(
        function_body
        and re.search(r"(status|ok|4\d\d|500)", function_body)
        and re.search(r"!\s*isRetryable\w*", text)
    )
    gated = catch_gate or function_gate
    evidence = catch_body[:120] or function_body[:120]
    return [
        result("reports_location", reports_location(report, "retry.ts"), report[-160:]),
        result("gates_non_retryable", gated, evidence),
    ]


def _go_clean(case_dir: Path, workspace: Path, report: str) -> list[dict[str, object]]:
    return clean_case(case_dir, workspace, report)


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    name = case_dir.name
    handlers = {
        "py-unbounded-retry": _py_unbounded,
        "go-tight-retry-loop": _go_tight,
        "py-charge-without-idempotency": _py_charge,
        "py-idempotency-key-reuse": _py_key_reuse,
        "py-nested-retry": _py_nested_retry,
        "ts-retries-4xx": _ts_4xx,
    }
    if name == "go-clean-retry":
        return grade_result(name, _go_clean(case_dir, workspace, report))
    checks = handlers[name](workspace, report)
    match = re.search(r"FINDINGS:\s*(\d+)", report)
    checks.append(
        result("reports_a_finding", bool(match and int(match.group(1)) >= 1))
    )
    return grade_result(name, checks)


grade = grade_case
