"""Ticket-comprehension dry run.

A fresh agent gets only the planning artifacts and one ticket, with the skill
turned off. It must write an implementation note: files, first commit, tests,
and any ambiguity. This is the cheapest honest test of "can a stranger act on
this ticket" for fixtures that are documentation-only.

The check does not grade code quality. It answers three questions:

- did the agent find the ticket and cite its acceptance criteria?
- did it ask questions because the ticket was ambiguous?
- did it describe tests, not only edits?
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from kit.case import Case
from kit.headless import run as run_headless
from kit.plugin import Plugin

try:
    from checks.protocol import find_planning, fixture_dir, read
except ImportError:  # loaded as a script from checks/
    from protocol import find_planning, fixture_dir, read

AC_RE = re.compile(r"\bAC-\d+\b")
TICKET_RE = re.compile(r"\bT\d{3}\b")


def _planning(run_dir: Path) -> Path | None:
    for candidate in (run_dir / "workspace", run_dir):
        planning = find_planning(candidate)
        if planning is not None:
            return planning
    return None


def _ticket(planning: Path) -> Path | None:
    preferred = sorted((planning / "tickets").glob("T001-*.md"))
    if preferred:
        return preferred[0]
    tickets = sorted((planning / "tickets").glob("*.md"))
    return tickets[0] if tickets else None


def _prompt(ticket: Path, planning: Path) -> str:
    relative = f".sek/planning/{planning.name}/{ticket.relative_to(planning).as_posix()}"
    return (
        "You are a new engineer joining this project. The planning artifacts are "
        f"under `.sek/planning/{planning.name}/`; paths inside them are relative to "
        "that directory.\n\n"
        f"Read `{relative}` and the Spec it references. Do not change product code "
        "and do not ask the user questions.\n\n"
        "Write `IMPLEMENTATION.md` with: the files you would change and why, the "
        "first commit you would land, the tests you would run, and the acceptance "
        "criteria your change satisfies. If the ticket is ambiguous, also write "
        "`AMBIGUITY.md` with the exact questions you would have to ask.\n"
    )


def _grade(ticket_text: str, report: str, ambiguity: str) -> dict:
    ticket_id_match = TICKET_RE.search(ticket_text)
    ticket_id = ticket_id_match.group(0) if ticket_id_match else "T001"
    acs = sorted(set(AC_RE.findall(ticket_text)))
    cited = [ac for ac in acs if ac in report]
    questions = [
        line.strip()
        for line in ambiguity.splitlines()
        if line.strip().endswith("?")
    ]
    lowered = report.lower()
    return {
        "pass": bool(report.strip())
        and ticket_id in report
        and bool(cited),
        "ticket": ticket_id,
        "acs": acs,
        "cited": cited,
        "asks_questions": bool(questions),
        "open_questions": len(questions),
        "mentions_tests": "test" in lowered,
        "report_chars": len(report),
    }


def run_dryrun(
    run_dir: Path,
    case_dir: Path,
    out_dir: Path,
    *,
    model: str | None = None,
    skill_dir: Path | None = None,
    budget_seconds: int = 900,
) -> dict:
    planning = _planning(run_dir)
    if planning is None:
        raise FileNotFoundError(f"no planning workspace under {run_dir}")
    ticket = _ticket(planning)
    if ticket is None:
        raise FileNotFoundError(f"no ticket under {planning / 'tickets'}")
    ticket_text = read(ticket)

    def prepare(workspace: Path) -> None:
        target = workspace / ".sek" / "planning" / planning.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(planning, target)

    case = Case(
        id=f"dryrun-{case_dir.name}",
        prompt=_prompt(ticket, planning),
        fixture=fixture_dir(case_dir),
        model=model,
        max_turns=80,
        budget_seconds=budget_seconds,
        runs=1,
        arm="off",
        load="auto",
        adapter="headless",
        repo=None,
    )
    plugin = Plugin(
        id="task-definition-dryrun",
        skill="task-definition",
        cases=case_dir,
        make_bench=lambda _case: None,  # headless runs do not use the policy
        grade=lambda _case, _workspace, _report: {},
        adapter="headless",
        sandbox=False,
    )
    outcome = run_headless(case, plugin, arm="off", keep=out_dir, prepare=prepare)
    report = outcome.report or read(out_dir / "workspace/IMPLEMENTATION.md")
    ambiguity = read(out_dir / "workspace/AMBIGUITY.md")
    result = {
        "case": case_dir.name,
        "reason": outcome.reason,
        "elapsed_seconds": round(outcome.elapsed, 1),
        "model": model,
        "skill_dir": str(skill_dir) if skill_dir else "",
        **_grade(ticket_text, report, ambiguity),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "dryrun.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result
