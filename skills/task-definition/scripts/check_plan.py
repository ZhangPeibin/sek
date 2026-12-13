#!/usr/bin/env python3
"""Check a complete plan: criteria, coverage, parents, dependencies, cycles, requirements.
Usage: python3 scripts/check_plan.py .sek/planning/<slug> (exit 0 pass, 1 findings, 2 unusable)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

AC = re.compile(r"\bAC-\d+\b")
FEATURE = re.compile(r"\bF\d{3}\b")
TICKET = re.compile(r"\bT\d{3}\b")
REQ = re.compile(r"\bREQ-\d+\b")
EXCLUDED = re.compile(r"\b(?:excluded?|not covered)\b[:\s]+(AC-\d+)", re.I)


def section(text: str, heading: str) -> str:
    match = re.search(rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)", text, re.M | re.S)
    return match.group(1) if match else ""

def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")

def check_specs(specs: list[Path]) -> tuple[list[str], set[str]]:
    problems, criteria = [], set()
    for path in specs:
        text = read(path)
        ids = set(AC.findall(section(text, "Acceptance Criteria")))
        if not ids:
            problems.append(f"{path.name}: no acceptance criteria")
        for ac in ids:
            criteria.add(ac)
            line = next((line for line in text.splitlines() if ac in line), "")
            if "demonstrated by" not in line.lower():
                problems.append(f"{path.name}: {ac} has no 'demonstrated by' surface")
    return problems, criteria

def check_tickets(tickets: list[Path], criteria: set[str], features: set[str]) -> list[str]:
    problems, covered, graph = [], set(), {}
    ids = {m.group() for p in tickets if (m := TICKET.search(p.name))}

    for path in tickets:
        text = read(path)
        parent = re.search(r"\*\*Parent Feature:\*\*\s*(F\d{3})", text)
        name = path.name
        if not parent:
            problems.append(f"{name}: no parent Feature")
        elif parent[1] not in features:
            problems.append(f"{name}: parent {parent[1]} is not in the code plan")

        covers = {ac for line in section(text, "Requirements").splitlines() if "<" not in line for ac in AC.findall(line)}
        blocked = {tid for line in section(text, "Blocked by").splitlines() if "<" not in line for tid in TICKET.findall(line)}
        ticket_id = TICKET.search(name)
        if ticket_id:
            graph[ticket_id[0]] = blocked
        if not covers:
            problems.append(f"{name}: covers no acceptance criterion")
        covered |= covers | set(EXCLUDED.findall(text))
        for dependency in sorted(blocked - ids):
            problems.append(f"{name}: blocked by {dependency}, which does not exist")

    visiting, done = set(), set()

    def cyclic(node: str) -> bool:
        if node in visiting:
            return True
        if node in done:
            return False
        visiting.add(node)
        found = any(cyclic(child) for child in graph.get(node, ()) if child in graph)
        visiting.remove(node)
        done.add(node)
        return found

    for node in graph:
        if cyclic(node):
            problems.append(f"ticket graph has a cycle at {node}")
            break
    problems.extend(f"{ac}: no ticket covers it and no exclusion is recorded" for ac in sorted(criteria - covered))
    return problems

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    workspace = parser.parse_args().workspace
    specs = sorted((workspace / "specs").glob("*.md"))
    tickets = sorted((workspace / "tickets").glob("*.md"))
    if not specs and not tickets:
        print(f"no specs or tickets under {workspace}", file=sys.stderr)
        return 2

    brief_path = workspace / "requirement-brief.md"
    brief = read(brief_path) if brief_path.is_file() else ""
    plan = read(workspace / "code-plan.md") if (workspace / "code-plan.md").is_file() else ""
    requirements, features = set(REQ.findall(brief)), set(FEATURE.findall(plan))
    problems, criteria = check_specs(specs)
    corpus = plan + "\n" + "\n".join(map(read, specs))
    if requirements and plan:
        problems.extend(f"{req}: not present in the code plan or a spec" for req in sorted(requirements - set(REQ.findall(corpus))))
    problems.extend(check_tickets(tickets, criteria, features))

    print(f"specs: {len(specs)}  tickets: {len(tickets)}  criteria: {len(criteria)}")
    if problems:
        print("\n".join(f"FAIL {p}" for p in problems))
        print(f"\n{len(problems)} problem(s). Fix them before the gate.")
        return 1
    print("ok: every criterion is demonstrated and covered, every edge resolves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
