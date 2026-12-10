#!/usr/bin/env python3
"""Check the Markdown rule files under rules/team/ and rules/tech/.

Runs on every pull request and fails on a cheap, objective defect:
- a rule file name that is not lowercase kebab-case
- no single H1, or an H1 that is not the first line
- a missing Purpose, Scope, or Rules/Checklist section
- a relative link that points to a file that does not exist
- the mandatory file not linked from the root README

It stays out of the judgment calls. Content quality is for review, not a
script. Standard library only, so CI needs no install step.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE_DIRS = [ROOT / "rules" / "team", ROOT / "rules" / "tech"]
MANDATORY = "rules/team/ai-engineering-rules.md"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
H1_RE = re.compile(r"^#\s+(.+)$")
H2_RE = re.compile(r"^##\s+(.+)$")


def iter_rule_files() -> list[Path]:
    files: list[Path] = []
    for directory in RULE_DIRS:
        if directory.is_dir():
            files.extend(sorted(directory.glob("*.md")))
            files.extend(sorted(directory.glob("*/*.md")))
    return files


def strip_fences(text: str) -> list[tuple[int, str]]:
    """Return (line_number, line) for lines outside fenced code blocks."""
    result: list[tuple[int, str]] = []
    fence: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)[0] * 3
            if fence is None:
                fence = marker
            elif line.strip().startswith(fence):
                fence = None
            continue
        if fence is None:
            result.append((number, line))
    return result


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    relative = path.relative_to(ROOT)

    if not NAME_RE.match(path.name):
        problems.append(f"{relative}: file name is not lowercase kebab-case")

    text = path.read_text(encoding="utf-8")
    visible = strip_fences(text)

    h1 = [(n, m.group(1)) for n, line in visible for m in [H1_RE.match(line)] if m]
    if len(h1) != 1:
        problems.append(f"{relative}: expected exactly one H1, found {len(h1)}")
    else:
        first_content = next(
            (n for n, line in visible if line.strip()), None
        )
        if first_content != h1[0][0]:
            problems.append(f"{relative}: H1 must be the first non-empty line")

    headings = {m.group(1).strip() for _, line in visible for m in [H2_RE.match(line)] if m}
    for required in ("Purpose", "Scope"):
        if required not in headings:
            problems.append(f"{relative}: missing '## {required}' section")
    if "Rules" not in headings and "Checklist" not in headings:
        problems.append(f"{relative}: missing '## Rules' or '## Checklist' section")

    for number, line in visible:
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            if " " in target:
                target = target.split(" ", 1)[0]
            if target.startswith(("#", "http://", "https://", "mailto:")) or not target:
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            resolved = (path.parent / clean).resolve()
            if not resolved.exists():
                problems.append(f"{relative}:{number}: broken link -> {target}")

    return problems


def check_readme() -> list[str]:
    readme = ROOT / "README.md"
    if not readme.is_file():
        return ["README.md not found"]
    if MANDATORY not in readme.read_text(encoding="utf-8"):
        return [f"README.md: does not link the mandatory {MANDATORY}"]
    return []


def main() -> int:
    files = iter_rule_files()
    if not files:
        print("no rule files found", file=sys.stderr)
        return 1

    problems: list[str] = []
    for path in files:
        problems.extend(check_file(path))
    problems.extend(check_readme())

    if problems:
        for problem in problems:
            print(problem)
        print(f"\n{len(problems)} problem(s) in {len(files)} rule file(s).")
        return 1

    print(f"ok: {len(files)} rule file(s) passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
