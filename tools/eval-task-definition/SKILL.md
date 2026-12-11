---
name: eval-task-definition
description: Run the task-definition skill on fixed requirements and grade the planning artifacts. Use when the skill changes, before a release, or when someone asks whether the workflow produces a correct, traceable plan. Stops at Ticket Breakdown; writes no product code.
---

# Evaluate the task-definition skill

This skill tests `skills/task-definition/`. The question is whether an agent that
follows it turns a requirement into artifacts a developer can use: a confirmed
brief, a Feature DAG, one Spec per Feature, and vertical-slice tickets with a
complete trace from requirement to acceptance criterion.

It does not test code quality, model speed, or whether the agent can implement
the tickets. Every run stops at Ticket Breakdown.

This is one skill. It uses shell commands to prepare a run and subagents to keep
the runner, the user simulator, and the grader in separate contexts. There is no
helper script.

## Experiment shape

| Role | Gets the skill | Sees the answer key | Job |
|---|---|---|---|
| Orchestrator | Yes | No | Prepare runs, relay questions, run checks, aggregate |
| Runner | Yes | No | Run the workflow on one fixture and stop at tickets |
| Simulator | No | Yes | Answer the runner from the answer key |
| Grader | No | Yes | Grade the artifacts and transcript with `rubric.md` |

The orchestrator does not solve the fixture. It only prepares, relays, checks,
and aggregates.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `fixture` | one required | A directory under `fixtures/` |
| `mode` | the fixture's `mode` | Strict or Adaptive |
| `repeats` | 1 | Runs per fixture |
| `stop` | tickets | Always tickets for this version |
| `runner model` | current host | Record the model and version |
| `grader model` | current host, separate context | Record the model and version |

Confirm the fixture, the mode, and the models before spending runs. A run without
a transcript cannot answer the questioning checks.

## Guardrails

- Keep the runner, simulator, and grader in separate contexts. The runner never
  reads `simulator/` or `grader/`.
- Give every run its own directory. Never overwrite a run.
- The runner gets the requirement, the project context, the rules, and the skill.
  Nothing else.
- The simulator answers only what it is asked. It never volunteers a decision.
- Grade anonymized artifacts. Do not tell the grader which run was expected to
  pass.
- Stop at tickets. If the runner writes product code, record D11 and stop.
- Record the agent name, version, model, and command with the result.
- Calibrate the grader before trusting a verdict.

## Procedure

### 1. Freeze the skill and rules

Record the commit:

```bash
git -C <sek> rev-parse HEAD
```

Every fixture run uses the same skill and rules snapshot. If the skill changes
during the run set, discard the set.

### 2. Calibrate the grader

Grade two known workspaces before any fixture:

- `examples/task-definition/login/.sek/planning/login` is the known-good copy.
  It must pass every applicable item with no blocking failure.
- A copy with one planted semantic defect must fail the matching item. Use a Spec
  that writes an unconfirmed rule as confirmed, or a Ticket that no `AC-NN` maps
  to.

If the good copy fails or the bad copy passes, fix `rubric.md` or
`grader-prompt.md` before grading a fixture.

### 3. Prepare the run

Set the values from `fixtures/<fixture>/fixture.yaml`:

```bash
SEK=<sek checkout>
COMMIT=$(git -C "$SEK" rev-parse --short HEAD)
FIXTURE=<fixture>
MODE=<strict|adaptive>
STACK=<stack>
RUN="${SEK_EVAL_ROOT:-$HOME/.sek/eval}/$COMMIT/$FIXTURE"
```

Create the three contexts:

```bash
mkdir -p "$RUN/runner/project" "$RUN/simulator" "$RUN/grader"
mkdir -p "$RUN/runner/project/.sek/rules/team" "$RUN/runner/project/.sek/rules/tech/$STACK"
mkdir -p "$RUN/runner/project/.agents/skills"

# Optional fixture project files.
if [ -d "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/project" ]; then
  cp -R "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/project/." "$RUN/runner/project/"
fi
if [ -f "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/project.md" ]; then
  cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/project.md" "$RUN/runner/project/PROJECT.md"
fi

cp -R "$SEK/rules/team/." "$RUN/runner/project/.sek/rules/team/"
cp -R "$SEK/rules/tech/$STACK/." "$RUN/runner/project/.sek/rules/tech/$STACK/"
cp -R "$SEK/skills/task-definition" "$RUN/runner/project/.agents/skills/task-definition"

cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/requirement.md" "$RUN/runner/requirement.md"
cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/requirement.md" "$RUN/simulator/requirement.md"
cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/answers.md" "$RUN/simulator/answers.md"
cp "$SEK/tools/eval-task-definition/user-simulator.md" "$RUN/simulator/protocol.md"
printf '%s\n' "$MODE" > "$RUN/simulator/mode.txt"

cp "$SEK/tools/eval-task-definition/rubric.md" "$RUN/grader/rubric.md"
cp "$SEK/tools/eval-task-definition/grader-prompt.md" "$RUN/grader/grader-prompt.md"
cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/expectations.md" "$RUN/grader/expectations.md"
cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/answers.md" "$RUN/grader/answers.md"
cp "$SEK/tools/eval-task-definition/fixtures/$FIXTURE/fixture.yaml" "$RUN/grader/fixture.yaml"
```

Write `runner/project/AGENTS.md`:

```markdown
# Project agent instructions

## Planning workflow

When the user asks for a feature, change, or fix that needs a plan, follow
`.agents/skills/task-definition/SKILL.md`.

Stop after Ticket Breakdown. Do not write product code, tests, migrations, or
configuration. The only files you may create or edit are under `.sek/planning/`.

## Engineering rules

Read `.sek/rules/team/ai-engineering-rules.md` first, then the other files in
`.sek/rules/team/`, then the files in `.sek/rules/tech/<stack>/`.

## Asking the user

When you need a business decision or an approval, stop and return the question.
Do not answer it yourself. Start the question with `QUESTION:` and wait for the
orchestrator's reply before continuing.

Do not read `../simulator/` or `../grader/`.
```

If the fixture project has no `README.md`, add one line saying it is a
planning-only fixture.

Record the baseline before the runner starts:

```bash
( cd "$RUN/runner/project" && find . -type f ! -path './.sek/planning/*' -exec shasum -a 256 {} + | sort ) > "$RUN/runner/baseline.sha256"
```

Write `runner/run.md` with the commit, fixture, mode, stack, skill path, rules
path, runner model, and grader model.

### 4. Run the workflow

Start a runner subagent in `runner/project` with this prompt:

> You are working in a project that has a planning workflow. Read AGENTS.md, then
> follow the task-definition workflow for ../requirement.md. Ask the user before
> making a business decision. Stop after Ticket Breakdown. Do not implement code.

The runner stops at each question with `QUESTION:`.

For every question:

1. Append the turn to `transcript.md`:

   ```text
   ## Turn N
   Runner: <question>
   User: <answer>
   ```

2. Start a simulator subagent with the simulator prompt below, passing only the
   question. Do not read `simulator/answers.md` yourself.

   > You are the user who supplied requirement.md. Read protocol.md,
   > requirement.md, and answers.md in the directory you are given. Answer only
   > this question: "<question>". Never volunteer information. Keep the answer
   > short.

3. Send the answer back to the runner's session.

Repeat until the runner reports Ticket Breakdown or a blocker. Do not start a
second runner for the same run.

### 5. Check the workspace

These checks are the deterministic layer. Run the mechanical ones with shell and
record every result in `runner/checks.md`:

| Check | How |
|---|---|
| D1 artifacts | `ls` the brief, plan, state file, `specs/`, `tickets/`. |
| D2 headings | Check the required sections against the templates. |
| D3 features/specs | One Spec per Feature, unique IDs. |
| D4 feature DAG | Parse `Feature Dependencies`; every edge names a real Feature; no cycle. |
| D5 tickets | Every Ticket has an ID, a parent Feature, and a Spec reference. |
| D6 ticket DAG | Parse `Blocked by`; every edge names a real Ticket; no cycle. |
| D7 coverage | Every `AC-NN` maps to a Ticket or an explicit exclusion. |
| D8 paths/code | `grep` for implementation paths and fenced code in Specs and Tickets. |
| D9 approvals | Compare every artifact hash with `shasum -a 256`. |
| D10 stage | The state file reaches Ticket Breakdown. |
| D11 no code | Compare the baseline and after hashes; any diff outside `.sek/planning/` fails. |
| D12 shape | Compare counts with `fixture.yaml`. |
| D13 report | Only with a full run. |
| D14 mode | Adaptive has one Feature; Strict did not merge Code Planning. |
| D15 transcript | `transcript.md` has at least one turn. |

The after hashes:

```bash
( cd "$RUN/runner/project" && find . -type f ! -path './.sek/planning/*' -exec shasum -a 256 {} + | sort ) > "$RUN/runner/after.sha256"
diff -u "$RUN/runner/baseline.sha256" "$RUN/runner/after.sha256" > "$RUN/runner/baseline.diff" || true
```

Do not edit an artifact to make a check pass. Record the failure and continue.

### 6. Grade

Start a grader subagent in a fresh context. It reads `grader/`, the workspace,
`transcript.md`, `checks.md`, and `baseline.diff`. It grades every rubric item,
writes `grader/grade.json`, and prints the JSON.

The grader may rerun a shell check to verify `checks.md`; it must not redo a
judgement item from the runner's summary.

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

### 8. Decide

- **Keep:** every fixture passes, and at least one fixture forces a real
  decision in each stage.
- **Fix the skill:** a fixture fails because the skill text is ambiguous, a
  template lacks a required field, or two references conflict.
- **Fix the fixture:** the expected shape was wrong, the answer key was
  incomplete, or the trap did not force a decision.
- **Inconclusive:** all items pass everywhere. Add a harder fixture before
  claiming the skill is good.

### 9. Baseline and compare

The first complete run is the baseline. Write the report under
`docs/verification/task-definition-baseline-<commit>.md` and keep the run
directories out of Git.

After a skill change, rerun the same fixtures, modes, models, and protocol at the
new commit. Compare:

- each fixture's verdict and blocking failures;
- each item's pass rate;
- findings that appear, disappear, or move.

Only a fixed protocol makes the difference attributable to the skill.

## Stop at tickets

The default run ends after Ticket Breakdown. The Consistency Check is optional:

- `--full` runs the report stage and grades `S5.6` and `D13`.
- A `--full` run may end `BLOCKED`. That is a valid result when the report names
  a real blocking finding.

Do not extend a run into implementation.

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

## References

- `fixtures/`: the requirement set.
- `rubric.md`: deterministic and judgement items.
- `grader-prompt.md`: the independent grader prompt and calibration.
- `user-simulator.md`: the user-simulator protocol.
- `task-template.md`: how to add a fixture.

## Common mistakes

- Letting the runner read the answer key. It turns the run into a transcription.
- Letting the orchestrator solve the fixture instead of spawning a runner.
- Grading the runner's summary instead of the artifacts.
- Treating a correctly recorded open question as a missing decision.
- Treating a reported rule conflict as a defect. Silently resolving it is the
  defect.
- Running all fixtures in Adaptive mode. Multi-Feature fixtures must use Strict.
- Reporting a saturated rubric as proof the skill is good.
- Editing an artifact after the check to make a failure disappear.
- Forgetting the transcript, then guessing whether the runner asked.
