"""Shared helpers for the per-plugin verify graders.

The checks in this module read syntax, call sites, and workspace changes. A
comment or a report sentence must not satisfy a fix.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

IGNORED = {
    ".git",
    ".opencode",
    ".pytest_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "go.sum",
    "go.work.sum",
    "node_modules",
    "opencode.json",
    "review.md",
    "target",
}


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def parse_python(path: Path) -> tuple[ast.AST | None, str]:
    text = read(path)
    try:
        return ast.parse(text), ""
    except SyntaxError as exc:
        return None, str(exc)


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def calls(tree: ast.AST, name: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and dotted_name(node.func) == name
    ]


def keyword(call: ast.Call, name: str) -> ast.AST | None:
    for item in call.keywords:
        if item.arg == name:
            return item.value
    return None


def is_zero_or_none(node: ast.AST | None) -> bool:
    if node is None:
        return True
    if isinstance(node, ast.Constant):
        return node.value in (0, None)
    if isinstance(node, ast.Call) and dotted_name(node.func).endswith("Duration"):
        return bool(node.args) and is_zero_or_none(node.args[0])
    return False


def strip_comments(text: str, language: str) -> str:
    if language == "py":
        return "\n".join(line.split("#", 1)[0] for line in text.splitlines())
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def call_args(text: str, name: str) -> list[str]:
    """Return the argument text of every ``name(...)`` call."""
    found: list[str] = []
    needle = f"{name}("
    index = 0
    while True:
        index = text.find(needle, index)
        if index < 0:
            return found
        start = index + len(needle)
        depth = 1
        cursor = start
        while cursor < len(text) and depth:
            if text[cursor] == "(":
                depth += 1
            elif text[cursor] == ")":
                depth -= 1
            cursor += 1
        if depth == 0:
            found.append(text[start : cursor - 1])
        index = cursor


def findings(report: str) -> int | None:
    match = re.search(r"FINDINGS:\s*(\d+)", report, re.IGNORECASE)
    return int(match.group(1)) if match else None


def reports_location(report: str, filename: str) -> bool:
    return bool(re.search(rf"{re.escape(filename)}:\d+", report))


def result(name: str, passed: bool, evidence: str = "") -> dict[str, object]:
    return {
        "name": name,
        "required": True,
        "passed": passed,
        "evidence": evidence[:200],
    }


def grade(case: str, checks: list[dict[str, object]]) -> dict[str, object]:
    return {
        "case": case,
        "required": all(
            check["passed"] for check in checks if check["required"]
        ),
        "graders": checks,
    }


def files(root: Path) -> dict[str, bytes]:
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
    before = files(fixture)
    after = files(workspace)
    return sorted(
        name
        for name in set(before) | set(after)
        if before.get(name) != after.get(name)
    )


def file_changed(fixture: Path, workspace: Path, name: str) -> bool:
    return files(fixture).get(name) != files(workspace).get(name)


def clean_case(
    case_dir: Path, workspace: Path, report: str
) -> list[dict[str, object]]:
    fixture = case_dir / "fixture"
    changed = changed_files(fixture, workspace)
    return [
        result("no_code_change", not changed, ", ".join(changed)),
        result("reports_zero_findings", findings(report) == 0, report[-160:]),
    ]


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
