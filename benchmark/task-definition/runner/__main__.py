# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Drive the task-definition benchmark.

    uv run benchmark/task-definition/runner/__main__.py smoke
    uv run benchmark/task-definition/runner/__main__.py run \\
        --case benchmark/task-definition/cases/mirror-notes \\
        --runs 3 --keep benchmark/task-definition/reports/mirror-notes
    uv run benchmark/task-definition/runner/__main__.py batch --runs 3 --jobs 3
    uv run benchmark/task-definition/runner/__main__.py batch --arm both \\
        --runs 3 --jobs 3
    uv run benchmark/task-definition/runner/__main__.py dryrun \\
        --run benchmark/task-definition/reports/<batch>/<case>/run-1 \\
        --case benchmark/task-definition/cases/<case>

``smoke`` proves tmux can drive a real TUI turn. ``run`` drives one case as a
scripted user until the protocol contract passes. ``batch`` runs cases into one
directory. ``dryrun`` gives one ticket to a fresh agent with the skill off.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
BENCHMARK = TASK.parent
CASES = TASK / "cases"
REPORTS = TASK / "reports"
SKILL = BENCHMARK.parent / "skills/task-definition"

sys.path.insert(0, str(BENCHMARK))
sys.path.insert(0, str(TASK))

from bench import TaskDefinitionBench  # noqa: E402
from checks.dryrun import run_dryrun  # noqa: E402
from kit.case import load_case  # noqa: E402
from kit.plugin import activate_skill  # noqa: E402
from kit.runner import run as drive  # noqa: E402
from kit.session import TmuxError, smoke  # noqa: E402


def configure_arm(workspace: Path, arm: str, local_skill: bool) -> None:
    """Put the working-tree skill in the workspace, or deny it for OFF."""
    if arm == "off":
        activate_skill(workspace, "task-definition", "off", sandbox=False)
        return
    if local_skill:
        activate_skill(workspace, "task-definition", "on", sandbox=False)


def run_once(
    case_dir: Path,
    keep: Path | None,
    max_turns: int | None,
    quiet: bool,
    local_skill: bool = False,
    arm: str = "on",
) -> bool:
    case = load_case(case_dir, max_turns)
    if not quiet:
        print(
            f"case: {case.id} arm: {arm} budget: {case.budget_seconds}s "
            f"max turns: {case.max_turns}"
        )
    bench = TaskDefinitionBench(
        skill_dir=SKILL if local_skill else None,
        case_dir=case_dir,
        arm=arm,
    )
    outcome = drive(
        case,
        bench,
        keep=keep,
        prepare=lambda workspace: configure_arm(workspace, arm, local_skill),
    )
    if quiet:
        print(
            f"{case.id}: done={outcome.done} reason={outcome.reason} "
            f"elapsed={outcome.elapsed:.0f}s"
        )
    else:
        print(f"done: {outcome.done} reason: {outcome.reason} elapsed: {outcome.elapsed:.0f}s")
        print(f"workspace: {outcome.workspace}")
        if keep is not None:
            print(f"report: {keep}")
    return outcome.done


def run(
    case_dir: Path,
    keep: Path | None,
    max_turns: int | None,
    runs: int = 1,
    quiet: bool = False,
    local_skill: bool = False,
    arm: str = "on",
) -> int:
    failed = 0
    for index in range(1, runs + 1):
        target = keep / f"run-{index}" if keep is not None and runs > 1 else keep
        if runs > 1:
            print(f"run {index} of {runs}")
        if not run_once(case_dir, target, max_turns, quiet, local_skill, arm):
            failed += 1
    return 0 if failed == 0 else 3


def batch(
    max_turns: int | None,
    jobs: int = 1,
    runs: int = 1,
    out: Path | None = None,
    local_skill: bool = False,
    only: set[str] | None = None,
    arm: str = "on",
) -> int:
    cases = sorted(path for path in CASES.iterdir() if (path / "case.json").is_file())
    if only:
        cases = [path for path in cases if path.name in only]
    if not cases:
        print(f"no cases under {CASES}", file=sys.stderr)
        return 1
    arms = ["on", "off"] if arm == "both" else [arm]
    batch_dir = out or REPORTS / f"batch-{time.strftime('%Y%m%d-%H%M%S')}"
    print(
        f"batch: {batch_dir} cases: {len(cases)} runs: {runs} jobs: {jobs} "
        f"arms: {','.join(arms)}"
    )
    failed = 0
    for current in arms:
        arm_root = batch_dir / current if len(arms) > 1 else batch_dir
        if jobs <= 1:
            for case_dir in cases:
                failed += (
                    0
                    if run(
                        case_dir,
                        arm_root / case_dir.name,
                        max_turns,
                        runs,
                        False,
                        local_skill,
                        current,
                    )
                    == 0
                    else 1
                )
                print()
        else:
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                futures = {
                    pool.submit(
                        run,
                        case_dir,
                        arm_root / case_dir.name,
                        max_turns,
                        runs,
                        True,
                        local_skill,
                        current,
                    ): case_dir
                    for case_dir in cases
                }
                for future in as_completed(futures):
                    case_dir = futures[future]
                    try:
                        code = future.result()
                    except Exception as exc:  # noqa: BLE001 - one case must not stop a batch
                        print(f"{case_dir.name}: error: {exc}", file=sys.stderr)
                        code = 1
                    failed += 0 if code == 0 else 1
    print(f"cases: {len(cases)} failed: {failed} jobs: {jobs} runs: {runs}")
    for current in arms:
        root = batch_dir / current if len(arms) > 1 else batch_dir
        print(f"summarize with --batch {root}")
    return 0 if failed == 0 else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    smoke_cmd = commands.add_parser("smoke", help="drive one TUI turn")
    smoke_cmd.add_argument("--timeout", type=float, default=180.0)

    run_cmd = commands.add_parser("run", help="run one case")
    run_cmd.add_argument("--case", required=True, type=Path)
    run_cmd.add_argument("--max-turns", type=int)
    run_cmd.add_argument("--keep", type=Path)
    run_cmd.add_argument("--runs", type=int, default=1, help="repetitions of the case")
    run_cmd.add_argument(
        "--skill",
        choices=("installed", "local"),
        default="installed",
        help="measure the installed skill (default) or the working-tree copy",
    )
    run_cmd.add_argument("--arm", choices=("on", "off"), default="on")

    batch_cmd = commands.add_parser("batch", help="run every case")
    batch_cmd.add_argument("--max-turns", type=int)
    batch_cmd.add_argument("--jobs", type=int, default=1, help="cases to run at once")
    batch_cmd.add_argument("--runs", type=int, default=1, help="repetitions of each case")
    batch_cmd.add_argument("--only", help="comma-separated case ids to run")
    batch_cmd.add_argument("--out", type=Path, help="batch directory")
    batch_cmd.add_argument("--skill", choices=("installed", "local"), default="installed")
    batch_cmd.add_argument("--arm", choices=("on", "off", "both"), default="on")

    dryrun_cmd = commands.add_parser("dryrun", help="give one ticket to a fresh agent")
    dryrun_cmd.add_argument("--run", required=True, type=Path, help="a kept run directory")
    dryrun_cmd.add_argument("--case", required=True, type=Path)
    dryrun_cmd.add_argument("--out", type=Path)
    dryrun_cmd.add_argument("--model")
    dryrun_cmd.add_argument("--budget-seconds", type=int, default=900)

    args = parser.parse_args()
    try:
        if args.command == "smoke":
            screen, workspace = smoke(timeout=args.timeout)
            print(f"workspace: {workspace}")
            print(screen[-2000:])
            return 0
        if args.command == "run":
            return run(
                args.case,
                args.keep,
                args.max_turns,
                args.runs,
                local_skill=args.skill == "local",
                arm=args.arm,
            )
        if args.command == "batch":
            return batch(
                args.max_turns,
                args.jobs,
                args.runs,
                args.out,
                args.skill == "local",
                {item.strip() for item in args.only.split(",")} if args.only else None,
                args.arm,
            )
        if args.command == "dryrun":
            out = args.out or REPORTS / f"dryrun-{args.case.name}"
            result = run_dryrun(
                args.run,
                args.case,
                out,
                model=args.model,
                skill_dir=SKILL,
                budget_seconds=args.budget_seconds,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["pass"] else 3
    except TmuxError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
