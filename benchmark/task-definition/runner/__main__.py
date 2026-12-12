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
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator import load_case, run_case, wait_ready
from tui import Session, TmuxError

HERE = Path(__file__).resolve().parent
CASES = HERE.parent / "cases"
REPORTS = HERE.parent / "reports"


def _stable_screen(tui: Session, timeout: float = 180.0) -> str:
    last = ""
    changed = time.monotonic()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(0.5)
        screen = "\n".join(
            line.rstrip() for line in tui.capture().splitlines()
        ).strip("\n")
        if screen != last:
            last = screen
            changed = time.monotonic()
            continue
        if time.monotonic() - changed >= 3:
            return screen
    return last


def smoke() -> int:
    with tempfile.TemporaryDirectory(prefix="sek-bench-") as workspace:
        tui = Session(Path(workspace))
        try:
            if not wait_ready(tui):
                print("smoke failed: TUI did not become ready", file=sys.stderr)
                return 1
            tui.send_text("Reply with exactly: ok")
            tui.send_key("Enter")
            screen = _stable_screen(tui)
        finally:
            tui.close()
    print(screen[-800:])
    if not any(line.strip() == "ok" for line in screen.splitlines()):
        print("smoke failed: no 'ok' reply", file=sys.stderr)
        return 1
    return 0


def run(case_dir: Path, keep: Path | None, max_turns: int | None) -> int:
    case = load_case(case_dir, max_turns)
    print(f"case: {case.id} budget: {case.budget_seconds}s max turns: {case.max_turns}")
    outcome = run_case(case, keep=keep)
    print(f"done: {outcome.done} ({outcome.reason})")
    print(f"text approvals: {outcome.text_approvals} form keys: {outcome.form_keys}")
    print(f"elapsed: {outcome.elapsed:.1f}s")
    print(f"workspace: {outcome.workspace}")
    if keep is not None:
        print(f"report: {keep}")
    return 0 if outcome.done else 3


def batch(max_turns: int | None) -> int:
    cases = sorted(
        path for path in CASES.iterdir() if (path / "case.json").is_file()
    )
    if not cases:
        print(f"no cases under {CASES}", file=sys.stderr)
        return 1
    failed = 0
    for case_dir in cases:
        keep = REPORTS / case_dir.name
        code = run(case_dir, keep, max_turns)
        failed += 0 if code == 0 else 1
        print()
    print(f"cases: {len(cases)} failed: {failed}")
    return 0 if failed == 0 else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("smoke", help="drive one TUI turn")

    run_cmd = commands.add_parser("run", help="drive one case to status: done")
    run_cmd.add_argument("--case", required=True, type=Path)
    run_cmd.add_argument("--max-turns", type=int)
    run_cmd.add_argument("--keep", type=Path)

    batch_cmd = commands.add_parser("batch", help="run every case in order")
    batch_cmd.add_argument("--max-turns", type=int)

    args = parser.parse_args()
    try:
        if args.command == "smoke":
            return smoke()
        if args.command == "run":
            return run(args.case, args.keep, args.max_turns)
        if args.command == "batch":
            return batch(args.max_turns)
    except TmuxError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
