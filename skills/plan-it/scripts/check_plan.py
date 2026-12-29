#!/usr/bin/env python3
"""Check one planning stage, or the complete plan.

Usage:
    python3 scripts/check_plan.py <workspace> [--stage requirement|code-plan|specs|tickets|all]

``--stage requirement`` checks the brief against the saved source.
``--stage code-plan`` checks the Feature list, rationale, DAG, order, and constraints.
``--stage specs`` checks one Spec per Feature, AC surfaces, and Spec hygiene.
``--stage tickets`` checks parents, AC coverage, edges, cycles, and ticket hygiene.
``--stage all`` (the default) checks every stage and end-to-end requirement reachability.

Exit codes: 0 pass, 1 findings, 2 unusable workspace.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from planning_common import (
    REQ,
    Coverage,
    check_stage,
    feature_rows,
    plan_sections,
    read,
    spec_criteria,
    specs,
    tickets,
)

STAGES = ("requirement", "code-plan", "specs", "tickets", "all")


def counts(workspace: Path) -> str:
    brief, plan = plan_sections(workspace)
    spec_files = specs(workspace)
    criteria = sum(len(spec_criteria(read(path))) for path in spec_files)
    return (
        f"requirements: {len(REQ.findall(brief))}  "
        f"features: {len(feature_rows(plan))}  "
        f"specs: {len(spec_files)}  "
        f"tickets: {len(tickets(workspace))}  "
        f"criteria: {criteria}"
    )


def print_coverage(summary: list[Coverage]) -> None:
    for row in summary:
        detail = f"{row.spec} {row.item} {row.status}"
        if row.tickets:
            detail += ": " + ", ".join(row.tickets)
        if row.exclusions:
            detail += ("  excluded: " if row.tickets else ": ") + ", ".join(row.exclusions)
        print(detail)
    for label, prefix in (("stories", "Story "), ("criteria", "AC-")):
        states = [row.status for row in summary if row.item.startswith(prefix)]
        print(
            f"{label}: {len(states)}  covered: {states.count('covered')}  "
            f"excluded: {states.count('excluded')}  missing: {states.count('missing')}  "
            f"needs independent review: {states.count('needs independent review')}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    parser.add_argument(
        "--stage",
        choices=STAGES,
        default="all",
        help="the stage to check (default: all)",
    )
    args = parser.parse_args()

    if not args.workspace.is_dir():
        print(f"not a directory: {args.workspace}", file=sys.stderr)
        return 2
    if args.stage == "all" and not specs(args.workspace) and not tickets(args.workspace):
        print(f"no specs or tickets under {args.workspace}", file=sys.stderr)
        return 2

    summary: list[Coverage] = []
    problems = check_stage(args.workspace, args.stage, summary)
    print(f"stage: {args.stage}  {counts(args.workspace)}")
    if summary:
        print_coverage(summary)
    if problems:
        print("\n".join(f"FAIL {problem}" for problem in problems))
        print(f"\n{len(problems)} problem(s). Fix them before the gate.")
        return 1
    print("ok: the stage passes its structural checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
