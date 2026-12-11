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

The structural checks are in `SKILL.md` and `rubric.md`. The judgement checks
are in `rubric.md`. A run needs both: a clean structure does not prove the plan
is good, and a good-looking plan does not excuse a broken graph or a stale
approval.

## Layout

```text
tools/eval-task-definition/
├── SKILL.md                 the evaluation workflow
├── README.md                this file
├── rubric.md                structural and judgement items
├── grader-prompt.md         independent grader prompt and calibration
├── user-simulator.md        the user simulator protocol
├── task-template.md         how to add a fixture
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

Invoke this skill with one fixture, for example `simple-export`.

The skill:

1. Creates an isolated run with the runner project, the answer key, and the
   grading material.
2. Spawns a runner subagent in `runner/project`. The runner follows the
   task-definition skill and stops at each question.
3. Relays each question to a simulator subagent, which reads the answer key.
4. Records every exchange in `transcript.md`.
5. Runs the structural checks with shell commands and writes `checks.md`.
6. Spawns a grader subagent with the rubric, expectations, workspace,
   transcript, and checks.
7. Writes the report under `docs/verification/`.

There is no helper script. The full procedure, including calibration and
aggregation, is in `SKILL.md`.

## Run directory

```text
<root>/<commit>/<fixture>/
├── runner/
│   ├── project/          project copy, rules, skill, AGENTS.md
│   ├── requirement.md    the input, outside the project
│   ├── baseline.sha256   hashes before the run
│   ├── after.sha256      hashes after the run
│   ├── baseline.diff     the no-code check
│   ├── checks.md         structural check results
│   └── run.md            commit, mode, stack, models
├── simulator/            answer key and protocol; never shown to the runner
├── grader/               rubric, expectations, answer key, grade.json
└── transcript.md         every question, answer, and approval
```

The baseline hashes prove that the runner created no product code. A new or
changed file outside `.sek/planning/` is a `D11` failure.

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
- The simulator is an agent with the answer key. It is more faithful than a
  keyword script, but it still cannot discover a question the key did not
  anticipate. Add the question to the key and rerun.
- The grader is an agent. Calibrate it against the known-good example and a
  planted semantic defect before trusting a verdict.
- The tool does not run the Consistency Check by default. Use the full mode when
  the report is the thing under test.
