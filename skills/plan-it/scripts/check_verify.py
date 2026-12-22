#!/usr/bin/env python3
"""Check verification records, their verdicts, and their input hashes.

Usage:
    python3 scripts/check_verify.py <workspace> [--stage requirement|code-plan|specs|tickets|all] [--feature FNNN]

The gate for a stage is a Markdown record under ``metadata/verification``.
This script re-computes every input hash and rejects a record that claims more
than it checked. Exit codes: 0 pass, 1 findings, 2 unusable workspace.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from planning_common import check_verifications, expected_verifications


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="the .sek/planning/<slug> directory")
    parser.add_argument(
        "--stage",
        choices=("requirement", "code-plan", "specs", "tickets", "all"),
        default="all",
        help="the stage to check (default: all)",
    )
    parser.add_argument(
        "--feature",
        default=None,
        help="limit a specs or tickets check to one Feature, for example F001",
    )
    args = parser.parse_args()

    if not args.workspace.is_dir():
        print(f"not a directory: {args.workspace}", file=sys.stderr)
        return 2
    if args.feature and args.stage not in ("specs", "tickets", "all"):
        print("--feature is only valid with --stage specs, tickets, or all", file=sys.stderr)
        return 2

    stage = None if args.stage == "all" else args.stage
    expected = expected_verifications(args.workspace)
    selected = [
        item for item in expected
        if (stage is None or item["stage"] == stage)
        and (args.feature is None or item["feature"] == args.feature)
    ]
    problems = check_verifications(args.workspace, stage=stage, feature=args.feature)

    print(f"stage: {args.stage}  records: {len(selected)}")
    if problems:
        print("\n".join(f"FAIL {problem}" for problem in problems))
        print(f"\n{len(problems)} problem(s). Fix them, then run this check again.")
        return 1
    print("ok: every verification record passes and every input hash matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
