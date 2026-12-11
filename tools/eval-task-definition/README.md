# Evaluate the task-definition skill

This tool runs fixed requirements through `skills/task-definition/` and grades
the planning artifacts. It answers one question: does the workflow turn a
requirement into a confirmed, traceable plan that a developer can pick up?

It stops at Ticket Breakdown. It does not implement the tickets, run tests, or
judge code quality.

## What it measures

- Whether the requirement brief separates confirmed decisions, assumptions, and
  open questions, and invents no business rule.
- Whether the Code Plan splits by business capability, maps every requirement,
  and produces an acyclic Feature DAG.
- Whether each Feature gets one Spec with observable, numbered acceptance
  criteria and no implementation paths.
- Whether the tickets are vertical slices with complete blocked-by edges and a
  full Requirement to `AC-NN` to Ticket trace.
- Whether the runner respected the stages, the approvals, and the stop point.

The deterministic half is in `check_workspace.py`. The judgement half is in
`rubric.md`, graded by an independent agent. A run needs both: a clean script
does not prove the plan is good, and a good-looking plan does not excuse a broken
graph or a stale approval.

## Layout

```text
tools/eval-task-definition/
├── SKILL.md                 the evaluation workflow
├── README.md                this file
├── rubric.md                deterministic and judgement items
├── grader-prompt.md         independent grader prompt and calibration
├── user-simulator.md        the scripted user protocol
├── task-template.md         how to add a fixture
├── prepare_run.py           creates one isolated run
├── check_workspace.py       structural checks and --self-test
├── ask.py                   deterministic user simulator for a prepared run
└── fixtures/
    ├── simple-export/       one Feature, complete requirement
    ├── team-invitations/    four Features, shared audit dependency
    ├── refund-policy/       decisions the user refuses to make
    ├── audit-export-conflict/ a requirement that conflicts with a rule
    ├── rename-api-field/    a wide refactor with expand-contract
    └── build-failure-email/  one Feature, scope creep and an open question
```

Each fixture has a requirement, a project context sheet, an answer key for the
user simulator, and an expectations file with the intended shape and traps.

## Quick start

Check the instrument first:

```bash
python3 tools/eval-task-definition/check_workspace.py --self-test
```

Prepare one run:

```bash
python3 tools/eval-task-definition/prepare_run.py simple-export \
  --run-id simple-export-adaptive
```

The command prints the runner prompt, the simulator directory, the grader
directory, and the check command. Run the agent in `runner/project`, relay each
question to a separate simulator context, and write `transcript.md`. For a
scripted run, the agent can ask through `python3 ../ask.py "<question>"` instead.

After the run:

```bash
python3 tools/eval-task-definition/check_workspace.py \
  --run-dir <root>/simple-export-adaptive/runner \
  --fixture tools/eval-task-definition/fixtures/simple-export \
  --json > <root>/simple-export-adaptive/grader/check.json
```

Then grade with `grader-prompt.md`. The full procedure, including calibration
and aggregation, is in `SKILL.md`.

## Run directory

`prepare_run.py` keeps the three contexts apart:

```text
<root>/<run-id>/
├── runner/
│   ├── project/          project copy, rules, skill, AGENTS.md
│   ├── requirement.md    the input, outside the project
│   └── run.json          baseline hashes for the no-code check
├── simulator/            answer key and protocol; never shown to the runner
├── grader/               rubric, expectations, answer key, check.json
└── transcript.md         every question, answer, and approval
```

The baseline hashes in `run.json` are how `check_workspace.py` proves that the
runner created no product code. A new or changed file outside `.sek/planning/`
is a `D11` failure.

## Commands

| Command | Purpose |
|---|---|
| `python3 check_workspace.py --self-test` | Prove the checker catches known defects |
| `python3 check_workspace.py WORKSPACE --full` | Check one planning workspace |
| `python3 check_workspace.py --run-dir DIR --fixture DIR --json` | Check a prepared run and test the fixture's expected counts |
| `python3 prepare_run.py FIXTURE --run-id ID` | Create an isolated run |
| `python3 prepare_run.py FIXTURE --mode adaptive` | Override the fixture's mode, to test escalation |
| `python3 ../ask.py "question"` | Ask the deterministic simulator from `runner/project` |

The scripts use only the Python standard library.

## Adding a fixture

Follow `task-template.md`. Every fixture needs a requirement, a project context,
an answer key, and expectations. The answer key must cover the questions a
reasonable runner would ask and must refuse the decisions that should stay open.

A fixture is useful when it has one primary pressure and a plausible wrong path:
over-splitting, adding a Feature the requirement did not ask for, picking a
business rule to keep moving, silently resolving a rule conflict, or renaming
across a codebase in one ticket.

## Optional control arm

To measure whether the skill adds anything, run the same fixture in a second
copy without the skill:

1. Remove `.agents/skills/task-definition/` and the planning section of
   `AGENTS.md`.
2. Use the same requirement and the same simulator answers.
3. Grade both arms with the same rubric, anonymized.

The pair is useful, but a single-arm result still identifies concrete skill
gaps. A control arm with no planning output at all is a weak result, not proof
that the skill is good.

## Limitations

- The fixtures use a project context sheet, not a runnable repository. They test
  planning, not code exploration. A failure may be the fixture's missing
  context, not the skill's fault; record it as a fixture gap.
- One repetition per fixture shows direction, not significance. Report counts,
  not p-values.
- The user simulator is scripted. It makes runs comparable, but it cannot
  discover a question the answer key did not anticipate. Add the question to the
  key and rerun.
- The grader is an agent. Calibrate it against the known-good example and a
  planted semantic defect before trusting a verdict.
- The tool does not run the Consistency Check by default. Use `--full` when the
  report is the thing under test.
