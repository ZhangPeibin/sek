"""Run a benchmark plugin against a skill.

    python3 benchmark/__main__.py list
    python3 benchmark/__main__.py run --skill verify-timeouts \\
        --case py-missing-http-timeout
    python3 benchmark/__main__.py batch --skill verify-timeouts --jobs 2
    python3 benchmark/__main__.py smoke --skill verify-timeouts

The skill under test is copied from this working tree into the case workspace,
so an edited skill is measured without reinstalling it globally.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"
sys.path.insert(0, str(HERE))

from kit.case import load_case
from kit.grading import render_markdown
from kit.headless import run as run_headless
from kit.plugin import (
    Plugin,
    PluginError,
    activate_skill,
    discover,
    load_plugin,
    skill_hash,
    skill_seen,
)
from kit.runner import run as run_tui
from kit.session import TmuxError, smoke as smoke_tui

INCOMPLETE = {"budget", "turns", "not-ready", "prepare"}


def _report_root() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return REPORTS / stamp


def _prepare(plugin: Plugin, case, arm: str):
    def prepare(workspace: Path) -> None:
        if plugin.prepare is not None:
            plugin.prepare(workspace, case, arm)
        activate_skill(workspace, plugin.skill, arm)

    return prepare


def _execute_once(plugin: Plugin, case_dir: Path, arm: str, keep: Path) -> dict:
    case = load_case(case_dir)
    bench = plugin.make_bench(case)
    adapter = case.adapter or plugin.adapter
    prepare = _prepare(plugin, case, arm)

    if adapter == "headless":
        outcome = run_headless(case, plugin, keep=keep, prepare=prepare)
        report = outcome.stdout
        reason = outcome.reason
        elapsed = outcome.elapsed
        workspace = outcome.workspace
    else:
        outcome = run_tui(case, bench, keep=keep, prepare=prepare)
        report = "\n".join(outcome.log)
        reason = outcome.reason
        elapsed = outcome.elapsed
        workspace = outcome.workspace

    graded = plugin.grade(case_dir, workspace, report)
    graded.update(
        {
            "arm": arm,
            "skill": plugin.skill,
            "skill_sha": skill_hash(plugin.skill),
            "skill_seen": skill_seen(report, plugin.skill),
            "elapsed_seconds": round(elapsed, 1),
            "reason": reason,
            "source": case.repo or {},
        }
    )
    keep.mkdir(parents=True, exist_ok=True)
    (keep / "grade.json").write_text(
        json.dumps(graded, indent=2) + "\n", encoding="utf-8"
    )
    (keep / "grade.md").write_text(render_markdown(graded), encoding="utf-8")
    return graded


def execute(
    plugin: Plugin,
    case_dir: Path,
    *,
    arm: str,
    keep: Path | None,
    runs: int | None,
    quiet: bool = False,
) -> dict:
    case = load_case(case_dir)
    count = runs or case.runs
    root = keep or (_report_root() / plugin.skill / case.id)
    results: list[dict] = []
    for index in range(count):
        try:
            results.append(
                _execute_once(plugin, case_dir, arm, root / f"run-{index + 1}")
            )
        except Exception as exc:  # noqa: BLE001 - report and continue the batch
            results.append(
                {
                    "case": case.id,
                    "required": False,
                    "reason": "prepare",
                    "error": str(exc),
                }
            )
    passed = sum(1 for result in results if result.get("required"))
    reasons = {str(result.get("reason")) for result in results}
    aggregate = {
        "case": case.id,
        "skill": plugin.skill,
        "arm": arm,
        "runs": count,
        "pass_rate": round(passed / count, 3) if count else 0.0,
        "required": passed == count,
        "reason": "done" if reasons == {"done"} else sorted(reasons),
        "results": results,
    }
    (root / "summary.json").write_text(
        json.dumps(aggregate, indent=2) + "\n", encoding="utf-8"
    )
    if not quiet:
        print(
            f"{plugin.skill}/{case.id}: pass {passed}/{count} "
            f"rate={aggregate['pass_rate']} reason={aggregate['reason']} "
            f"report={root}"
        )
        for result in results:
            failed = [
                check["name"]
                for check in result.get("graders", [])
                if check.get("required") and not check.get("passed")
            ]
            if failed:
                print(f"  failed: {', '.join(failed)}")
    return aggregate


def _plugin(skill: str) -> Plugin:
    plugins = discover()
    if skill not in plugins:
        raise PluginError(
            f"no plugin for skill {skill!r}; have: {', '.join(sorted(plugins))}"
        )
    return load_plugin(plugins[skill])


def _cases(plugin: Plugin) -> list[Path]:
    return sorted(
        path.parent for path in plugin.cases.glob("*/case.json") if path.is_file()
    )


def command_list() -> int:
    for name, path in discover().items():
        try:
            plugin = load_plugin(path)
        except PluginError as exc:
            print(f"{name}\tERROR\t{exc}")
            continue
        cases = _cases(plugin)
        print(
            f"{plugin.skill}\t{plugin.adapter}\t{len(cases)} cases\t"
            f"{', '.join(case.name for case in cases)}"
        )
    return 0


def command_run(args: argparse.Namespace) -> int:
    plugin = _plugin(args.skill)
    cases = _cases(plugin)
    if args.case:
        matching = [case for case in cases if case.name == args.case]
        if not matching:
            raise PluginError(f"{args.skill} has no case {args.case!r}")
        cases = matching
    failed = 0
    incomplete = 0
    for case_dir in cases:
        result = execute(
            plugin,
            case_dir,
            arm=args.arm,
            keep=Path(args.keep) if args.keep else None,
            runs=args.runs,
        )
        if result["reason"] != "done":
            incomplete += 1
        elif not result["required"]:
            failed += 1
    if incomplete:
        return 3
    return 0 if failed == 0 else 1


def command_batch(args: argparse.Namespace) -> int:
    plugin = _plugin(args.skill)
    cases = _cases(plugin)
    if not cases:
        print(f"{args.skill} has no cases", file=sys.stderr)
        return 1
    root = Path(args.keep) if args.keep else _report_root() / plugin.skill
    failed = 0
    incomplete = 0
    if args.jobs <= 1:
        for case_dir in cases:
            result = execute(
                plugin,
                case_dir,
                arm=args.arm,
                keep=root / case_dir.name,
                runs=args.runs,
            )
            if result["reason"] != "done":
                incomplete += 1
            elif not result["required"]:
                failed += 1
    else:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = {
                pool.submit(
                    execute,
                    plugin,
                    case_dir,
                    arm=args.arm,
                    keep=root / case_dir.name,
                    runs=args.runs,
                    quiet=True,
                ): case_dir
                for case_dir in cases
            }
            for future in as_completed(futures):
                case_dir = futures[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    print(f"{case_dir.name}: error: {exc}", file=sys.stderr)
                    failed += 1
                    continue
                print(
                    f"{case_dir.name}: rate={result['pass_rate']} "
                    f"reason={result['reason']}"
                )
                if result["reason"] != "done":
                    incomplete += 1
                elif not result["required"]:
                    failed += 1
    print(
        f"cases: {len(cases)} failed: {failed} incomplete: {incomplete} "
        f"jobs: {args.jobs} report: {root}"
    )
    if incomplete:
        return 3
    return 0 if failed == 0 else 1


def command_smoke(args: argparse.Namespace) -> int:
    if not args.skill:
        reason, screen = smoke_tui()
        print(screen[-800:])
        if reason:
            print(f"smoke failed: {reason}", file=sys.stderr)
            return 1
        return 0
    plugin = _plugin(args.skill)
    cases = _cases(plugin)
    if not cases:
        print(f"{args.skill} has no cases", file=sys.stderr)
        return 1
    result = execute(
        plugin, cases[0], arm="on", keep=None, runs=1
    )
    return 0 if result["required"] and result["reason"] == "done" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("list", help="list plugins and their cases")

    run_cmd = commands.add_parser("run", help="run one plugin")
    run_cmd.add_argument("--skill", required=True)
    run_cmd.add_argument("--case")
    run_cmd.add_argument("--arm", choices=("on", "off"), default="on")
    run_cmd.add_argument("--runs", type=int)
    run_cmd.add_argument("--keep", type=Path)

    batch_cmd = commands.add_parser("batch", help="run every case in a plugin")
    batch_cmd.add_argument("--skill", required=True)
    batch_cmd.add_argument("--arm", choices=("on", "off"), default="on")
    batch_cmd.add_argument("--runs", type=int)
    batch_cmd.add_argument("--jobs", type=int, default=1)
    batch_cmd.add_argument("--keep", type=Path)

    smoke_cmd = commands.add_parser("smoke", help="prove one case or the TUI works")
    smoke_cmd.add_argument("--skill")

    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            return command_list()
        if args.command == "run":
            return command_run(args)
        if args.command == "batch":
            return command_batch(args)
        if args.command == "smoke":
            return command_smoke(args)
    except PluginError as exc:
        print(f"plugin error: {exc}", file=sys.stderr)
        return 2
    except TmuxError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
