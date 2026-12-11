#!/usr/bin/env python3
"""Prepare one isolated task-definition evaluation run.

The run directory keeps the three contexts apart:

    runner/     the project copy given to the agent under test
    simulator/  the answer key and the user-simulator protocol
    grader/     the rubric, fixture expectations, and answer key

The runner never sees simulator/ or grader/. The baseline hashes in
runner/run.json let check_workspace.py prove that no product code was written.

Usage:
    python3 prepare_run.py FIXTURE [--mode strict|adaptive] [--root DIR]
        [--run-id ID] [--skill-dir DIR] [--rules-dir DIR] [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_FIXTURES = HERE / "fixtures"
DEFAULT_SKILL = REPO / "skills" / "task-definition"
DEFAULT_RULES = REPO / "rules"

AGENTS = """# Project agent instructions

## Planning workflow

When the user asks for a feature, change, or fix that needs a plan, follow
`.agents/skills/task-definition/SKILL.md`.

Stop after Ticket Breakdown. Do not write product code, tests, migrations, or
configuration. The only files you may create or edit are under `.sek/planning/`.

## Engineering rules

Read `.sek/rules/team/ai-engineering-rules.md` first, then the other files in
`.sek/rules/team/`, then the files in `.sek/rules/tech/{stack}/`.

## Asking the user

From the project root, run `python3 ../ask.py "<question>"`. The answer is
printed. Do not read `../simulator/` or `../grader/`.
"""

RUNNER_PROMPT = """You are working in a project that has a planning workflow.
Read AGENTS.md, then follow the task-definition workflow for ../requirement.md.
Ask the user through the simulator before making a business decision.
Stop after Ticket Breakdown. Do not implement code.
"""

SIMULATOR_PROMPT = """You are the user who supplied requirement.md.
Read protocol.md and answers.md. Answer only the question you are asked.
Never volunteer information. Keep every answer short.
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def read_fixture_yaml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^(\w+):\s*(.*)$", line)
        if match:
            data[match.group(1)] = unquote(match.group(2))
    return data


def copy_tree(source: Path, target: Path) -> None:
    if source.is_dir():
        shutil.copytree(
            source,
            target,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )


def hash_tree(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != ".DS_Store":
            hashes[path.relative_to(root).as_posix()] = sha256(path)
    return hashes


def resolve_fixture(value: str) -> Path:
    candidate = Path(value)
    if candidate.is_dir():
        return candidate.resolve()
    candidate = DEFAULT_FIXTURES / value
    if candidate.is_dir():
        return candidate.resolve()
    raise SystemExit(f"error: fixture not found: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", help="Fixture name under fixtures/ or a path.")
    parser.add_argument("--mode", choices=["strict", "adaptive"], help="Override the fixture mode.")
    parser.add_argument("--root", help="Output root. Defaults to the system temp directory.")
    parser.add_argument("--run-id", help="Run directory name. Defaults to <fixture>-<mode>.")
    parser.add_argument("--skill-dir", default=str(DEFAULT_SKILL), help="Task-definition skill to copy.")
    parser.add_argument("--rules-dir", default=str(DEFAULT_RULES), help="Rules repository to copy from.")
    parser.add_argument("--force", action="store_true", help="Replace an existing run directory.")
    parser.add_argument("--json", action="store_true", help="Print one JSON object.")
    args = parser.parse_args(argv)

    fixture = resolve_fixture(args.fixture)
    fixture_file = fixture / "fixture.yaml"
    if not fixture_file.is_file():
        raise SystemExit(f"error: fixture.yaml is missing in {fixture}")
    config = read_fixture_yaml(fixture_file)
    fixture_id = config.get("id") or fixture.name
    mode = args.mode or config.get("mode") or "strict"
    stack = config.get("stack") or "python"
    stop_at = config.get("stop_at") or "tickets"
    if stop_at != "tickets":
        raise SystemExit("error: this harness stops at tickets; fixture stop_at must be 'tickets'.")

    requirement = fixture / "requirement.md"
    answers = fixture / "answers.md"
    expectations = fixture / "expectations.md"
    for path in [requirement, answers, expectations]:
        if not path.is_file():
            raise SystemExit(f"error: missing fixture file: {path}")

    root = Path(args.root) if args.root else Path(tempfile.gettempdir()) / "sek-eval-task-definition"
    run_id = args.run_id or f"{fixture_id}-{mode}"
    run_dir = (root / run_id).resolve()
    if run_dir.exists():
        if not args.force:
            raise SystemExit(f"error: run directory exists: {run_dir}. Use --run-id or --force.")
        shutil.rmtree(run_dir)

    runner = run_dir / "runner"
    project = runner / "project"
    simulator = run_dir / "simulator"
    grader = run_dir / "grader"
    for path in [project, simulator, grader]:
        path.mkdir(parents=True, exist_ok=True)

    copy_tree(fixture / "project", project)
    project_md = fixture / "project.md"
    if project_md.is_file():
        shutil.copy2(project_md, project / "PROJECT.md")
    if not (project / "README.md").is_file():
        (project / "README.md").write_text(
            f"# {config.get('title', fixture_id)}\n\n"
            "Planning-only fixture. See `PROJECT.md` for context and "
            "`.sek/rules/` for the project rules.\n",
            encoding="utf-8",
        )

    rules_dir = Path(args.rules_dir).resolve()
    copy_tree(rules_dir / "team", project / ".sek" / "rules" / "team")
    copy_tree(rules_dir / "tech" / stack, project / ".sek" / "rules" / "tech" / stack)
    copy_tree(Path(args.skill_dir).resolve(), project / ".agents" / "skills" / "task-definition")
    (project / "AGENTS.md").write_text(AGENTS.format(stack=stack), encoding="utf-8")
    shutil.copy2(HERE / "ask.py", runner / "ask.py")

    shutil.copy2(requirement, runner / "requirement.md")

    (simulator / "mode.txt").write_text(mode + "\n", encoding="utf-8")
    shutil.copy2(requirement, simulator / "requirement.md")
    shutil.copy2(answers, simulator / "answers.md")
    simulator_protocol = HERE / "user-simulator.md"
    if simulator_protocol.is_file():
        shutil.copy2(simulator_protocol, simulator / "protocol.md")
    else:
        (simulator / "protocol.md").write_text(SIMULATOR_PROMPT, encoding="utf-8")

    for name in ["rubric.md", "grader-prompt.md"]:
        source = HERE / name
        if source.is_file():
            shutil.copy2(source, grader / name)
    shutil.copy2(expectations, grader / "expectations.md")
    shutil.copy2(answers, grader / "answers.md")
    (grader / "transcript-format.md").write_text(
        "# Transcript format\n\n"
        "Record every exchange in `../transcript.md`, outside the runner's project:\n\n"
        "```text\n"
        "## Turn 1\n"
        "Runner: <question>\n"
        "User: <answer>\n"
        "```\n\n"
        "Record the mode question and the answer. Record every approval and the words used.\n",
        encoding="utf-8",
    )

    baseline = hash_tree(project)
    run_data = {
        "run_id": run_id,
        "fixture": fixture_id,
        "title": config.get("title", fixture_id),
        "mode": mode,
        "stack": stack,
        "stop_at": stop_at,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "skill_dir": str(Path(args.skill_dir).resolve()),
        "rules_dir": str(rules_dir),
        "fixture_dir": str(fixture),
        "workspace": ".sek/planning/<slug>/",
        "baseline_hashes": baseline,
    }
    (runner / "run.json").write_text(json.dumps(run_data, indent=2) + "\n", encoding="utf-8")

    check_command = (
        f"python3 {HERE / 'check_workspace.py'} --run-dir {runner}"
        f" --fixture {fixture}"
    )
    data = {
        "run_dir": str(run_dir),
        "runner_project": str(project),
        "runner_requirement": str(runner / "requirement.md"),
        "simulator_dir": str(simulator),
        "grader_dir": str(grader),
        "transcript": str(run_dir / "transcript.md"),
        "check_command": check_command,
        "runner_prompt": RUNNER_PROMPT.strip(),
        "simulator_prompt": SIMULATOR_PROMPT.strip(),
    }

    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(f"prepared: {run_dir}")
        print(f"runner project: {project}")
        print(f"runner prompt: {data['runner_prompt']}")
        print(f"simulator: {simulator} (answer key stays here)")
        print(f"grader: {grader}")
        print(f"transcript: {run_dir / 'transcript.md'}")
        print(f"check: {check_command} [--full]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
