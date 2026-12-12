#!/usr/bin/env python3
"""Check planning artifacts before an approval gate.

    python3 scripts/check_plan.py .sek/planning/<slug>

Runs the checks that a person would otherwise do from memory:

- every Spec acceptance criterion names what demonstrates it
- every acceptance criterion is covered by a ticket or explicitly excluded
- every ticket names a parent Feature that exists in the code plan
- every blocking edge names a real ticket, and the graph has no cycle
- every requirement id from the brief appears in the code plan or a spec

Pass `--ticket T001` to check one ticket while it is being written: its parent
Feature must exist, its Spec must exist, and every criterion it claims must be
in that Spec. Set-level coverage, edges, and cycles run without the flag.

Exit code 0 when every check passes, 1 otherwise. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

AC_RE = re.compile(r"\bAC-\d+\b")
FEATURE_RE = re.compile(r"\bF\d{3}\b")
TICKET_RE = re.compile(r"\bT\d{3}\b")
REQ_RE = re.compile(r"\bREQ-\d+\b")
EXCLUDE_RE = re.compile(r"\b(?:excluded?|not covered)\b[:\s]+(AC-\d+)", re.IGNORECASE)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """Return the body under a Markdown heading, up to the next heading."""
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(1) if match else ""


def usable(line: str) -> bool:
    return "<" not in line


def check_specs(specs: list[Path]) -> tuple[list[str], set[str], dict[str, str]]:
    problems: list[str] = []
    acs: set[str] = set()
    owners: dict[str, str] = {}
    for path in specs:
        text = read(path)
        ids = sorted(set(AC_RE.findall(section(text, "Acceptance Criteria"))))
        if not ids:
            problems.append(f"{path.name}: no acceptance criteria")
        for ac in ids:
            acs.add(ac)
            line = next(
                (line for line in text.splitlines() if ac in line), ""
            )
            if "demonstrated by" not in line.lower():
                problems.append(f"{path.name}: {ac} has no 'demonstrated by' surface")
            for ticket in re.findall(r"\bT\d{3}\b", line):
                owners.setdefault(ac, ticket)
    return problems, acs, owners


def parse_ticket(path: Path) -> dict[str, object]:
    text = read(path)
    parent = re.search(r"\*\*Parent Feature:\*\*\s*(F\d{3})", text)
    covers = {
        ac
        for line in section(text, "Requirements").splitlines()
        if usable(line)
        for ac in AC_RE.findall(line)
    }
    blocked = {
        ticket
        for line in section(text, "Blocked by").splitlines()
        if usable(line)
        for ticket in TICKET_RE.findall(line)
    }
    return {"path": path, "parent": parent.group(1) if parent else "", "covers": covers, "blocked": blocked}


def spec_criteria(path: Path) -> set[str]:
    return set(AC_RE.findall(section(read(path), "Acceptance Criteria")))


def check_one_ticket(
    path: Path, specs: list[Path], features: set[str], ticket_ids: set[str]
) -> list[str]:
    problems: list[str] = []
    ticket = parse_ticket(path)
    name = path.name
    if not ticket["parent"]:
        problems.append(f"{name}: no parent Feature")
    elif ticket["parent"] not in features:
        problems.append(f"{name}: parent {ticket['parent']} is not in the code plan")
    if not ticket["covers"]:
        problems.append(f"{name}: covers no acceptance criterion")

    spec_path = None
    for line in read(path).splitlines():
        if "**Spec:**" in line:
            match = re.search(r"`?([^`\s]+\.md)`?", line)
            if match:
                spec_path = path.parent.parent / match.group(1)
            break
    if spec_path is None:
        problems.append(f"{name}: no Spec reference")
    elif not spec_path.is_file():
        problems.append(f"{name}: Spec {spec_path.name} does not exist")
    else:
        criteria = spec_criteria(spec_path)
        for ac in sorted(ticket["covers"] - criteria):
            problems.append(f"{name}: claims {ac}, which is not in {spec_path.name}")

    for dependency in sorted(ticket["blocked"]):
        if dependency not in ticket_ids:
            problems.append(f"{name}: blocked by {dependency}, which does not exist")
    return problems


def check_tickets(
    tickets: list[Path], acs: set[str], features: set[str]
) -> tuple[list[str], set[str]]:
    problems: list[str] = []
    covered: set[str] = set()
    ids = {TICKET_RE.search(path.name).group(0) for path in tickets if TICKET_RE.search(path.name)}
    parsed = [parse_ticket(path) for path in tickets]

    for ticket in parsed:
        name = Path(ticket["path"]).name
        if not ticket["parent"]:
            problems.append(f"{name}: no parent Feature")
        elif ticket["parent"] not in features:
            problems.append(f"{name}: parent {ticket['parent']} is not in the code plan")
        covered |= ticket["covers"]
        for dependency in ticket["blocked"]:
            if dependency not in ids:
                problems.append(f"{name}: blocked by {dependency}, which does not exist")
        if not ticket["covers"]:
            problems.append(f"{name}: covers no acceptance criterion")

    graph = {
        TICKET_RE.search(str(ticket["path"])).group(0): ticket["blocked"]
        for ticket in parsed
        if TICKET_RE.search(str(ticket["path"]))
    }
    visiting: set[str] = set()
    done: set[str] = set()

    def walk(node: str) -> bool:
        if node in done:
            return False
        if node in visiting:
            return True
        visiting.add(node)
        for nxt in graph.get(node, set()):
            if nxt in graph and walk(nxt):
                return True
        visiting.remove(node)
        done.add(node)
        return False

    for node in graph:
        if walk(node):
            problems.append(f"ticket graph has a cycle at {node}")
            break

    for path in tickets:
        for ac in EXCLUDE_RE.findall(read(path)):
            covered.add(ac)

    for ac in sorted(acs - covered):
        problems.append(f"{ac}: no ticket covers it and no exclusion is recorded")

    return problems, covered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    parser.add_argument(
        "--ticket",
        help="check one ticket id while it is being written, such as T001",
    )
    args = parser.parse_args()

    workspace = args.workspace
    specs = sorted((workspace / "specs").glob("*.md"))
    tickets = sorted((workspace / "tickets").glob("*.md"))
    if not specs and not tickets:
        print(f"no specs or tickets under {workspace}", file=sys.stderr)
        return 2

    brief = read(workspace / "requirement-brief.md") if (workspace / "requirement-brief.md").is_file() else ""
    plan = read(workspace / "code-plan.md") if (workspace / "code-plan.md").is_file() else ""
    requirements = set(REQ_RE.findall(brief))
    features = set(FEATURE_RE.findall(plan))

    problems: list[str] = []
    if args.ticket:
        ticket_files = [
            path for path in tickets if TICKET_RE.search(path.name) and args.ticket in path.name
        ]
        if not ticket_files:
            print(f"no ticket named {args.ticket} under {workspace / 'tickets'}", file=sys.stderr)
            return 2
        ticket_ids = {
            TICKET_RE.search(path.name).group(0)
            for path in tickets
            if TICKET_RE.search(path.name)
        }
        for path in ticket_files:
            problems.extend(check_one_ticket(path, specs, features, ticket_ids))
        print(f"ticket: {ticket_files[0].name}")
        if problems:
            for problem in problems:
                print(f"FAIL {problem}")
            print(f"\n{len(problems)} problem(s). Fix before the next ticket.")
            return 1
        print("ok: parent, Spec, criteria, and edges resolve.")
        return 0

    if requirements and plan:
        corpus = plan + "\n" + "\n".join(read(path) for path in specs)
        for req in sorted(requirements - set(REQ_RE.findall(corpus))):
            problems.append(f"{req}: not present in the code plan or a spec")

    spec_problems, acs, _ = check_specs(specs)
    problems.extend(spec_problems)
    ticket_problems, _ = check_tickets(tickets, acs, features)
    problems.extend(ticket_problems)

    print(f"specs: {len(specs)}  tickets: {len(tickets)}  criteria: {len(acs)}")
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"\n{len(problems)} problem(s). Fix them before the gate.")
        return 1

    print("ok: every criterion is demonstrated and covered, every edge resolves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
