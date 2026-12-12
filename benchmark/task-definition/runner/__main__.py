"""Entry point for the task-definition benchmark.

    python3 benchmark/task-definition/runner/__main__.py smoke
    python3 benchmark/task-definition/runner/__main__.py run \\
        --case benchmark/task-definition/cases/mirror-notes \\
        --keep benchmark/task-definition/reports/run-1
    python3 benchmark/task-definition/runner/__main__.py batch

`smoke` proves tmux can drive a real TUI turn. `run` drives one case as a
scripted user until `status: done`. `batch` runs every case in order.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
BENCHMARK = TASK.parent
CASES = TASK / "cases"
REPORTS = TASK / "reports"

sys.path.insert(0, str(BENCHMARK))
sys.path.insert(0, str(TASK))

from bench import TaskDefinitionBench
from kit.case import load_case
from kit.runner import run as drive
from kit.session import TmuxError, smoke


def run(
    case_dir: Path,
    keep: Path | None,
    max_turns: int | None,
    quiet: bool = False,
) -> int:
    case = load_case(case_dir, max_turns)
    if not quiet:
        print(f"case: {case.id} budget: {case.budget_seconds}s max turns: {case.max_turns}")
    outcome = drive(case, TaskDefinitionBench(), keep=keep)
    if quiet:
        print(
            f"{case.id}: done={outcome.done} reason={outcome.reason} "
            f"{outcome.elapsed:.0f}s"
        )
    else:
        print(f"done: {outcome.done} ({outcome.reason})")
        print(f"text approvals: {outcome.counts.texts} form keys: {outcome.counts.keys}")
        print(f"elapsed: {outcome.elapsed:.1f}s")
        print(f"workspace: {outcome.workspace}")
        if keep is not None:
            print(f"report: {keep}")
    return 0 if outcome.done else 3


def batch(max_turns: int | None, jobs: int = 1) -> int:
    cases = sorted(
        path for path in CASES.iterdir() if (path / "case.json").is_file()
    )
    if not cases:
        print(f"no cases under {CASES}", file=sys.stderr)
        return 1
    failed = 0
    if jobs <= 1:
        for case_dir in cases:
            failed += 0 if run(case_dir, REPORTS / case_dir.name, max_turns) == 0 else 1
            print()
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {
                pool.submit(
                    run, case_dir, REPORTS / case_dir.name, max_turns, True
                ): case_dir
                for case_dir in cases
            }
            for future in as_completed(futures):
                case_dir = futures[future]
                try:
                    code = future.result()
                except Exception as exc:  # noqa: BLE001 - report and keep going
                    print(f"{case_dir.name}: error: {exc}", file=sys.stderr)
                    code = 1
                failed += 0 if code == 0 else 1
    print(f"cases: {len(cases)} failed: {failed} jobs: {jobs}")
    return 0 if failed == 0 else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("smoke", help="drive one TUI turn")

    run_cmd = commands.add_parser("run", help="drive one case to status: done")
    run_cmd.add_argument("--case", required=True, type=Path)
    run_cmd.add_argument("--max-turns", type=int)
    run_cmd.add_argument("--keep", type=Path)

    batch_cmd = commands.add_parser("batch", help="run every case")
    batch_cmd.add_argument("--max-turns", type=int)
    batch_cmd.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="cases to run at the same time (default 1; parallel runs skew timing)",
    )

    args = parser.parse_args()
    try:
        if args.command == "smoke":
            reason, screen = smoke()
            print(screen[-800:])
            if reason:
                print(f"smoke failed: {reason}", file=sys.stderr)
                return 1
            return 0
        if args.command == "run":
            return run(args.case, args.keep, args.max_turns)
        if args.command == "batch":
            return batch(args.max_turns, args.jobs)
    except TmuxError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
