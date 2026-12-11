---
name: eval-task-definition
description: Run the task-definition skill on several fixed requirements and grade the planning artifacts. Use when the skill changes, before a release, or when someone asks whether the workflow produces a correct, traceable plan. Stops at Ticket Breakdown; writes no product code.
---

# Evaluate the task-definition skill

This skill tests `skills/task-definition/`. The question is whether an agent that
follows it turns a requirement into artifacts a developer can use: a confirmed
brief, a Feature DAG, one Spec per Feature, and vertical-slice tickets with a
complete trace from requirement to acceptance criterion.

It does not test code quality, model speed, or whether the agent can implement
the tickets. Every run stops at Ticket Breakdown.

## Experiment shape

| Role | Gets the skill | Job |
|---|---|---|
| Runner | Yes | Run the workflow on one fixture and stop at tickets |
| User simulator | No | Answer the runner from the fixture's answer key |
| Grader | No | Grade the artifacts and transcript with `rubric.md` |
| Orchestrator | Yes | Prepare runs, relay messages, run checks, aggregate |
| Control runner | No | Optional: solve the same fixture without the skill |

Primary outcome: per-item pass or fail and a verdict per fixture. A control arm
shows whether the skill adds anything, but a missing control arm does not block
a skill-gap report.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `fixtures` | all under `fixtures/` | Requirements to run |
| `modes` | each fixture's `mode` | Strict or Adaptive |
| `repeats` | 1 | Runs per fixture |
| `agent` | current host | The agent command used for runs |
| `full` | false | Also run and grade the Consistency Check |

Confirm the fixture set and the agent before spending runs. A run with no
transcript cannot answer the questioning checks.

## Guardrails

- Keep the runner, simulator, and grader in separate contexts. The runner must
  never read `simulator/` or `grader/`.
- Give every run its own directory. Never overwrite a run.
- The runner gets the requirement, the project context, the rules, and the
  skill. Nothing else.
- The simulator answers only what is asked. It never volunteers a decision.
- Grade anonymized artifacts. Do not tell the grader which run was expected to
  pass.
- Stop at tickets. If the runner writes product code, record `D11` and stop the
  run.
- Record the agent name, version, model, and command with the result.
- Calibrate the grader before trusting a verdict.

## Procedure

### 1. Freeze the skill and rules

```bash
git -C <sek> rev-parse HEAD
```

Record the commit. Every fixture run uses the same skill and rules snapshot. If
the skill changes during the run set, discard the set.

### 2. Calibrate the instrument

Run the deterministic self-test:

```bash
python3 tools/eval-task-definition/check_workspace.py --self-test
```

It must report that the known-good example passes and that the planted missing
ticket, source path, stale approval, and cycle are caught. If it does not, fix
the checker before running a fixture.

Then calibrate the grader. Grade `examples/task-definition/login/` and a copy
with one semantic defect, for example an invented refund window written as a
confirmed rule. The good copy must pass; the bad copy must fail the matching
item. See `grader-prompt.md`.

### 3. Prepare the runs

```bash
python3 tools/eval-task-definition/prepare_run.py <fixture> --run-id <fixture>-<mode>
```

The command creates:

```text
<root>/<run-id>/
├── runner/       the project copy, the requirement, the skill, run.json
├── simulator/    the answer key and the protocol
├── grader/       the rubric, expectations, and answer key
└── transcript.md to be written by the orchestrator
```

Repeat for each fixture and repeat. Use a stable run id so the result can be
reproduced.

Done when every planned run has a `runner/run.json` and an empty transcript.

### 4. Run the workflow

Start the runner in `runner/project` with the prompt from `prepare_run.py`. It
must read `AGENTS.md` and follow `.agents/skills/task-definition/SKILL.md`.

For every question the runner asks:

1. Preferred: start a simulator turn with `simulator/protocol.md`,
   `simulator/requirement.md`, and `simulator/answers.md`, paste the runner's
   question and nothing else, and paste the answer back.
2. Scripted fallback: the runner runs `python3 ../ask.py "<question>"` from the
   project root. The script reads the key, prints one answer, and appends the
   exchange to `transcript.md`.
3. Append the exchange to `transcript.md` if the simulator agent produced it.

The simulator chooses the mode from `mode.txt` when asked. It approves an
artifact only after the runner shows it and asks. It names one concrete problem
when it refuses. The `ask.py` fallback always answers an approval request with
"Approved", so use a simulator agent when approval behavior is under test.

The runner stops after Ticket Breakdown. It does not implement code. If it tries,
stop it and record the code it wrote; `check_workspace.py` will also catch it.

Done when the workspace has the brief, plan, specs, tickets, state file, and a
transcript with every exchange.

### 5. Run the deterministic checks

```bash
python3 tools/eval-task-definition/check_workspace.py \
  --run-dir <root>/<run-id>/runner \
  --fixture tools/eval-task-definition/fixtures/<fixture> \
  [--full]
```

Save the JSON output as `grader/check.json`:

```bash
python3 tools/eval-task-definition/check_workspace.py \
  --run-dir <root>/<run-id>/runner \
  --fixture tools/eval-task-definition/fixtures/<fixture> \
  --json > <root>/<run-id>/grader/check.json
```

Exit 1 means at least one blocking structural defect. Do not edit the artifacts
to make the check pass. Record the failure and continue to grading.

Done when every run has `check.json`.

### 6. Grade

Start the grader in a fresh context with `grader-prompt.md`, `rubric.md`, the
fixture's `expectations.md` and `answers.md`, the workspace, `transcript.md`, and
`check.json`.

The grader returns one JSON object per run with every item, every blocking
failure, one finding per failure, and any skill gaps.

Done when every run has a grade JSON object.

### 7. Aggregate

Build one table:

```text
| fixture | mode | repetitions | verdict | blocking failures | skill gaps |
```

Then compute:

- pass rate per item across fixtures;
- items that fail in every fixture;
- items that pass in every fixture, which means the fixture set does not
  discriminate there;
- skill gaps grouped by skill file.

Done when the table, the item pass rates, and the skill gaps are written.

### 8. Decide

- **Keep:** every fixture passes, and at least one fixture forces a real
  decision in each stage.
- **Fix the skill:** a fixture fails because the skill text is ambiguous, a
  template lacks a required field, or two references conflict.
- **Fix the fixture:** the expected shape was wrong, the answer key was
  incomplete, or the trap did not force a decision.
- **Inconclusive:** all items pass everywhere. Add a harder fixture before
  claiming the skill is good.

Every decision names the artifact it changes and the fixture that exposed it.
Done when each finding has an action.

## Stop at tickets

The default run ends after Ticket Breakdown. The Consistency Check is optional:

- `--full` runs the report stage and grades `S5.6` and `D13`.
- A `--full` run may end `BLOCKED`. That is a valid result, not a runner
  failure, when the report names a real blocking finding.

Do not extend a run into implementation. Ticket quality is the last artifact
under test.

## Report shape

```markdown
# Task-definition evaluation: <commit>

## Settings

## Calibration

## Runs

| fixture | mode | repeats | verdict | blocking failures |
|---|---|---|---|---|

## Item results

## Skill gaps

## Fixture gaps

## Decisions

## Limitations
```

Write the report under `docs/verification/` and keep the run directories out of
Git. The report is the record; the run directories are the evidence.

## References

- `fixtures/`: the requirement set.
- `rubric.md`: deterministic and judgement items.
- `grader-prompt.md`: the independent grader prompt and calibration.
- `user-simulator.md`: the user-simulator protocol.
- `ask.py`: the deterministic simulator for a scripted run.
- `task-template.md`: how to add a fixture.
- `check_workspace.py`: structural checks and `--self-test`.
- `prepare_run.py`: isolated run setup.

## Common mistakes

- Letting the runner read the answer key. It turns the run into a transcription.
- Grading the runner's summary instead of the artifacts.
- Treating a correctly recorded open question as a missing decision.
- Treating a reported rule conflict as a defect. Silently resolving it is the
  defect.
- Running all fixtures in Adaptive mode. Multi-Feature fixtures must use Strict.
- Reporting a saturated rubric as proof the skill is good.
- Editing an artifact after the check to make a failure disappear.
- Forgetting the transcript, then guessing whether the runner asked.
