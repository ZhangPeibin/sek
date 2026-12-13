"""Run a benchmark plugin against a skill.

    python3 benchmark/__main__.py list
    python3 benchmark/__main__.py run --skill verify-timeouts \\
        --case py-missing-http-timeout --arm both --runs 3
    python3 benchmark/__main__.py batch --skill verify-timeouts --jobs 2
    python3 benchmark/__main__.py smoke --skill verify-timeouts

The skill under test is copied from this working tree into the case workspace,
so an edited skill is measured without reinstalling it globally.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"
sys.path.insert(0, str(HERE))

from kit.case import load_case
from kit.checks import render_markdown
from kit.errors import PreparationError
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


def _report_root() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    return REPORTS / stamp


def _prepare(plugin: Plugin, case, arm: str):
    def prepare(workspace: Path) -> None:
        if plugin.prepare is not None:
            plugin.prepare(workspace, case, arm)
        activate_skill(
            workspace, plugin.skill, arm, sandbox=plugin.sandbox
        )

    return prepare


def _execute_once(plugin: Plugin, case_dir: Path, arm: str, keep: Path) -> dict:
    case = load_case(case_dir)
    bench = plugin.make_bench(case)
    adapter = case.adapter or plugin.adapter
    prepare = _prepare(plugin, case, arm)
    workspace: Path | None = None
    try:
        if adapter == "headless":
            outcome = run_headless(
                case, plugin, arm=arm, keep=keep, prepare=prepare
            )
            workspace = outcome.workspace
            report = outcome.report
            reason = outcome.reason
            elapsed = outcome.elapsed
            returncode = outcome.returncode
            skill_loaded = outcome.skill_loaded
            session_id = outcome.session_id
            skill_calls = outcome.skill_calls
            tokens = outcome.tokens
            cost = outcome.cost
        else:
            tui_case = case
            if arm == "on" and case.load == "force":
                tui_case = replace(
                    case, prompt=f"@{plugin.skill} {case.prompt}"
                )
            outcome = run_tui(tui_case, bench, keep=keep, prepare=prepare)
            workspace = outcome.workspace
            report = "\n".join(outcome.log)
            reason = outcome.reason
            elapsed = outcome.elapsed
            returncode = 0
            skill_loaded = None
            session_id = None
            skill_calls = 0
            tokens = None
            cost = None

        if skill_loaded is not None:
            if arm == "on" and not skill_loaded:
                reason = "skill-not-loaded"
            elif arm == "off" and skill_loaded:
                reason = "skill-leak"

        graded = plugin.grade(case_dir, workspace, report)
        graded.update(
            {
                "arm": arm,
                "skill": plugin.skill,
                "model": case.model or "",
                "returncode": returncode,
                "skill_sha": skill_hash(plugin.skill),
                "skill_seen": (
                    skill_loaded
                    if skill_loaded is not None
                    else skill_seen(report, plugin.skill)
                ),
                "skill_calls": skill_calls,
                "skill_loaded": skill_loaded,
                "session_id": session_id,
                "tokens": tokens,
                "cost": cost,
                "elapsed_seconds": round(elapsed, 1),
                "reason": reason,
                "source": case.repo or {},
            }
        )
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "grade.json").write_text(
            json.dumps(graded, indent=2) + "\n", encoding="utf-8"
        )
        (keep / "grade.md").write_text(
            render_markdown(graded), encoding="utf-8"
        )
        return graded
    finally:
        if workspace is not None:
            shutil.rmtree(workspace, ignore_errors=True)


def _run_arm(
    plugin: Plugin,
    case,
    case_dir: Path,
    arm: str,
    root: Path,
    runs: int,
) -> dict:
    results: list[dict] = []
    for index in range(runs):
        try:
            results.append(
                _execute_once(plugin, case_dir, arm, root / f"run-{index + 1}")
            )
        except PreparationError as exc:
            results.append(
                {
                    "case": case.id,
                    "required": False,
                    "reason": "prepare",
                    "error": str(exc),
                }
            )
        except Exception as exc:  # noqa: BLE001 - report and keep the batch alive
            results.append(
                {
                    "case": case.id,
                    "required": False,
                    "reason": "error",
                    "error": str(exc),
                }
            )
    passed = sum(1 for result in results if result.get("required"))
    reasons = {str(result.get("reason")) for result in results}
    return {
        "case": case.id,
        "arm": arm,
        "runs": runs,
        "pass_rate": round(passed / runs, 3) if runs else 0.0,
        "required": passed == runs,
        "reason": "done" if reasons == {"done"} else sorted(reasons),
        "results": results,
    }


def execute(
    plugin: Plugin,
    case_dir: Path,
    *,
    arm: str,
    keep: Path | None,
    runs: int | None,
    threshold: float = 1.0,
    quiet: bool = False,
) -> dict:
    try:
        case = load_case(case_dir)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        root = keep or (_report_root() / plugin.skill / case_dir.name)
        root.mkdir(parents=True, exist_ok=True)
        summary = {
            "case": case_dir.name,
            "skill": plugin.skill,
            "required": False,
            "reason": "config",
            "error": str(exc),
        }
        (root / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        return summary

    count = runs or case.runs
    if count < 1:
        raise PluginError("runs must be at least 1")

    root = keep or (_report_root() / plugin.skill / case.id)
    root.mkdir(parents=True, exist_ok=True)
    arms = ["on", "off"] if arm == "both" else [arm]
    per_arm: dict[str, dict] = {}
    for name in arms:
        arm_root = root if len(arms) == 1 else root / name
        per_arm[name] = _run_arm(
            plugin, case, case_dir, name, arm_root, count
        )

    gate = per_arm.get("on") or per_arm["off"]
    delta = None
    if "on" in per_arm and "off" in per_arm:
        delta = round(
            per_arm["on"]["pass_rate"] - per_arm["off"]["pass_rate"], 3
        )

    summary = {
        "case": case.id,
        "skill": plugin.skill,
        "model": case.model or "",
        "runs": count,
        "arms": per_arm,
        "delta": delta,
        "threshold": threshold,
        "gate": gate["pass_rate"] >= threshold,
        "required": gate["required"],
        "reason": gate["reason"],
        "source": case.repo or {},
    }
    (root / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    if not quiet:
        arms_text = " ".join(
            f"{name}={result['pass_rate']}"
            for name, result in per_arm.items()
        )
        print(
            f"{plugin.skill}/{case.id}: {arms_text} delta={delta} "
            f"gate={summary['gate']} reason={gate['reason']} report={root}"
        )
        for name, arm_result in per_arm.items():
            for result in arm_result["results"]:
                failed = [
                    check["name"]
                    for check in result.get("graders", [])
                    if check.get("required") and not check.get("passed")
                ]
                if failed:
                    print(f"  {name} failed: {', '.join(failed)}")
    return summary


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


def _classify(result: dict, counts: dict[str, int]) -> None:
    reason = result.get("reason")
    if reason == "config":
        counts["config"] += 1
    elif reason != "done":
        counts["incomplete"] += 1
    elif not result.get("gate", result.get("required")):
        counts["failed"] += 1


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
    if not cases:
        print(f"{args.skill} has no cases", file=sys.stderr)
        return 1

    counts = {"failed": 0, "incomplete": 0, "config": 0}
    for case_dir in cases:
        keep = Path(args.keep) / case_dir.name if args.keep else None
        try:
            result = execute(
                plugin,
                case_dir,
                arm=args.arm,
                keep=keep,
                runs=args.runs,
                threshold=args.threshold,
            )
        except PluginError as exc:
            print(f"{case_dir.name}: config error: {exc}", file=sys.stderr)
            counts["config"] += 1
            continue
        _classify(result, counts)

    if counts["config"]:
        return 2
    if counts["incomplete"]:
        return 3
    return 0 if counts["failed"] == 0 else 1


def command_batch(args: argparse.Namespace) -> int:
    plugin = _plugin(args.skill)
    cases = _cases(plugin)
    if not cases:
        print(f"{args.skill} has no cases", file=sys.stderr)
        return 1

    root = Path(args.keep) if args.keep else _report_root() / plugin.skill
    counts = {"failed": 0, "incomplete": 0, "config": 0}

    if args.jobs <= 1:
        for case_dir in cases:
            try:
                result = execute(
                    plugin,
                    case_dir,
                    arm=args.arm,
                    keep=root / case_dir.name,
                    runs=args.runs,
                    threshold=args.threshold,
                )
            except PluginError as exc:
                print(f"{case_dir.name}: config error: {exc}", file=sys.stderr)
                counts["config"] += 1
                continue
            _classify(result, counts)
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
                    threshold=args.threshold,
                    quiet=True,
                ): case_dir
                for case_dir in cases
            }
            for future in as_completed(futures):
                case_dir = futures[future]
                try:
                    result = future.result()
                except PluginError as exc:
                    print(f"{case_dir.name}: config error: {exc}", file=sys.stderr)
                    counts["config"] += 1
                    continue
                except Exception as exc:  # noqa: BLE001
                    print(f"{case_dir.name}: error: {exc}", file=sys.stderr)
                    counts["incomplete"] += 1
                    continue
                arms_text = " ".join(
                    f"{name}={arm['pass_rate']}"
                    for name, arm in result["arms"].items()
                )
                print(
                    f"{case_dir.name}: {arms_text} "
                    f"delta={result.get('delta')} "
                    f"gate={result.get('gate')} "
                    f"reason={result['reason']}"
                )
                _classify(result, counts)

    print(
        f"cases: {len(cases)} failed: {counts['failed']} "
        f"incomplete: {counts['incomplete']} config: {counts['config']} "
        f"jobs: {args.jobs} report: {root}"
    )
    if counts["config"]:
        return 2
    if counts["incomplete"]:
        return 3
    return 0 if counts["failed"] == 0 else 1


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
        plugin, cases[0], arm="on", keep=None, runs=1, threshold=1.0
    )
    if result.get("reason") == "config":
        return 2
    if result["reason"] != "done":
        return 3
    return 0 if result["required"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("list", help="list plugins and their cases")

    run_cmd = commands.add_parser("run", help="run one plugin")
    run_cmd.add_argument("--skill", required=True)
    run_cmd.add_argument("--case")
    run_cmd.add_argument(
        "--arm", choices=("on", "off", "both"), default="on"
    )
    run_cmd.add_argument("--runs", type=int)
    run_cmd.add_argument("--threshold", type=float, default=1.0)
    run_cmd.add_argument("--keep", type=Path)

    batch_cmd = commands.add_parser("batch", help="run every case in a plugin")
    batch_cmd.add_argument("--skill", required=True)
    batch_cmd.add_argument(
        "--arm", choices=("on", "off", "both"), default="on"
    )
    batch_cmd.add_argument("--runs", type=int)
    batch_cmd.add_argument("--threshold", type=float, default=1.0)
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
    except (PluginError, ValueError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    except TmuxError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
