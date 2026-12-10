---
name: validate-rules
description: Run a multi-agent A/B rule regression test on the sek engineering-rules repo. Use when a rule changes, when someone asks whether the rules help, or before a release tag. Control and treatment agents solve the same new goal, some with the rules and some without; a red team hunts rule violations and blind judges pick the better output. Writes a verification report.
---

# Validate rules

This skill tests the `sek` rules themselves. The rules are the subject; external projects are disposable fixtures. The question is whether agents that get the rules produce better work than agents that do not.

The first run showed why a simple absolute score fails: on easy tasks both arms scored full marks, so the score could not tell them apart. This workflow fixes that with harder tasks, a calibration gate, an adversarial red team, and a blind pairwise comparison.

## Experiment shape

Run several agents on the same goal.

| Role | Gets the rules | Job |
|---|---|---|
| Control runner | No | Solve the task |
| Treatment runner | Yes | Solve the task and follow the rules |
| Red team | Yes | Find concrete rule violations in anonymized diffs |
| Pairwise judge | No | Compare two anonymized outputs, pick better or tie |
| Calibrator | Yes | Prove the rubric fails a bad diff and passes a good one |

Primary outcome: pairwise win rate plus violation counts. The absolute rubric is diagnostic, not the verdict.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `ref` | `HEAD` | The rule version under test |
| `fixtures` | none | One real project per stack |
| `tasks_per_stack` | 2 | New tasks per stack |
| `repeats` | 3 | Runs per arm per task |
| `agent` | `codex exec` | The command used for runs |
| `stacks` | from fixtures | Stacks to cover |

Confirm the values with the user before running. A run with no fixture measures nothing.

## Guardrails

- Calibrate before spending runs. If the rubric cannot fail a planted violation, it cannot answer the question.
- Copy each fixture to `/tmp` and run there. Never modify the real project.
- The control arm gets the task prompt only. The treatment arm gets the same prompt plus the rules snapshot. Nothing else differs.
- Strip a fixture's own agent instruction files, such as `AGENTS.md` and `docs/agents/`, from both copies. They can stall the run and compete with the rules. Keep files the fixture's tests need.
- Keep run identity out of the red team and judge input. Grade anonymized diffs.
- Collect diffs with `diff -ruN`. A plain `diff -ru` hides new test files as `Only in ...`.
- Record the agent name, version, model, and command. A result without them cannot be reproduced.
- If every rubric item passes in every run of both arms, the run is inconclusive. Do not report that as proof the rules do nothing. Redesign the task or the rubric.

## Roles

Use separate agent invocations so one role's context does not leak into another. If your subagent tool is read-only, run the runners, red team, and judges as CLI calls (`codex exec` by default) driven by the orchestrator.

## Procedure

### 1. Freeze the rules

```bash
git -C <sek> archive <ref> | tar -x -C /tmp/sek-rules-<ref>
git -C <sek> rev-parse <ref>^{commit}
```

Done when the snapshot exists and the commit hash is recorded.

### 2. Calibrate the instrument

Write one known-bad diff that plants at least three rule violations, and one known-good diff. Run the red team and the judge on both. The bad one must fail the planted items and lose the pairwise comparison. If it does not, fix `rubric.md` or `grader-prompt.md` before continuing.

Done when the bad diff scores low and the good diff scores high.

### 3. Write hard tasks

Use `task-template.md`. For each stack, write `tasks_per_stack` tasks that:
- force at least two rule areas;
- contain a plausible simple solution that violates a rule, such as logic in the transport, no failure test, or `unwrap` on input.

Done when each task has a prompt, a starting point, acceptance checks, the temptation it plants, and the rubric focus.

### 4. Prepare the pairs

For each task, make two identical copies of the fixture. Put the rules snapshot only in the treatment copy. Done when the copies differ only by the rules.

### 5. Run the arms

Run `repeats` times per arm. The control prompt is the task. The treatment prompt adds:

```text
Read and follow the rules in /tmp/sek-rules-<ref>/.
```

Save each run's diff, build output, and test output. Done when every arm and repetition has a saved run.

### 6. Run the red team

Give the red team the anonymized diffs and `adversary.md`. It lists concrete violations with `file:line` and ranks severity. Done when every diff has a violation list, including an empty list where none is found.

### 7. Run the pairwise judge

For each repetition, pair one control diff and one treatment diff, label them A and B, and run the judge with `grader-prompt.md`. The judge picks A, B, or tie, gives reasons, and may use the red-team list. Use two judges when the budget allows and record disagreement. Done when every pair has a verdict.

### 8. Aggregate

Compute:
- win, loss, and tie counts for treatment across pairs;
- violation counts per arm and per rule area;
- absolute scores for diagnostics.

Done when the numbers are recorded with the sample size.

### 9. Decide

- Treatment-favored: treatment wins more pairs than it loses, and shows fewer or equal violations.
- Control-favored: the reverse.
- Inconclusive: ties dominate, or every item passes in both arms.

Act on the result: keep the rule, fix it, or redesign the task. Fix before tagging when treatment loses or the red team finds violations the rules should have prevented. Done when each conclusion has an action.

## Report shape

```markdown
# Rule validation: <ref>

## Settings
## Calibration
## Tasks
## Results by stack
## Pairwise win rate
## Violations
## Per-rule findings
## Gaps and conflicts
## Decisions
## Limitations
```

## References

- `rubric.md`: the diagnostic items and forbidden behaviors.
- `task-template.md`: how to write a hard task with a planted temptation.
- `adversary.md`: the red-team prompt.
- `grader-prompt.md`: the blind pairwise comparison.

## Common mistakes

- Reporting a saturated rubric as "the rules are useless".
- Comparing absolute scores only, with no pairwise result.
- Easy tasks where both arms already succeed.
- A rubric that cannot fail a known-bad diff.
- Letting the red team or judge see which arm produced a diff.
- Giving the control arm the rules "for context".
