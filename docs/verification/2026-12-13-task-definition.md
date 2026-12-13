# Task-definition benchmark: baseline 2026-12-13

Three full batches of the same 19 cases, each against a different version of
`skills/task-definition/`. All runs used the scripted user in a real OpenCode
TUI, three cases at a time.

Raw reports are under `benchmark/task-definition/reports/` (gitignored).

## Results

| Batch | Workflow | Done | Median done time | Protocol pass (done) | Mean recall | Mean interactions |
|---|---|---:|---:|---:|---:|---:|
| 1 | five stages, self-checked gates | 9/19 (47%) | 21.9 min | 7/9 (78%) | 0.752 | not measured |
| 2 | five stages, scaled review, two scripts | 14/19 (74%) | 19.6 min | 10/14 (71%) | 0.761 | 40.1 |
| 3 | two stages, one approval each | 16/19 (84%) | 17.6 min | 12/16 (75%) | 0.675 | 17.9 |

Batch 3 is the baseline. Compared with batch 2 it finishes more cases, is 10%
faster, and needs less than half the interactions. Recall fell by 0.086; the
recall metric is a keyword proxy, so treat the direction as a signal, not a
score.

## What changed between batches

1. Batch 1 to 2: the consistency check was scaled by plan size, reviewers read
   only their artifact slice, only confirmed blocking findings opened a Change
   Proposal, and `check_plan.py` / `check_state.py` were added to the Spec,
   Ticket, and completion gates.
2. Batch 2 to 3: the five stages collapsed into Plan and Review, with one
   approval each. Per-stage and per-Spec approvals, the Adaptive mode, the
   per-ticket check instruction, and the per-Spec verifier were removed.

A decision-batch change was tried after batch 3 and reverted: one case improved,
one regressed, both were slower, and it produced invalid YAML.

## Known issues

1. Three cases did not finish in batch 3: `auth-session-expiry` and
   `billing-proration` hit the three-Change-Proposal cap, `webhook-delivery` hit
   the 30-minute budget.
2. Four of sixteen done runs failed the protocol check: the Review stage pointed
   at an approval that was never written, or was still pending when `status: done`
   was written.
3. The state file is written by the model. It has produced three classes of
   defect: a missing approval entry, a pending stage marked done, and invalid
   YAML from an unquoted colon in `invalidated_by`.
4. `examples/task-definition/login/` still shows the five-stage workflow.
5. Recall is a keyword proxy. It cannot judge whether a fact was understood,
   only whether its words appear.

## Reproduce

```sh
sek update
sek skills reinstall --force

python3 benchmark/task-definition/runner/__main__.py batch --jobs 3

for d in benchmark/task-definition/cases/*/; do
  c=$(basename "$d")
  uv run benchmark/task-definition/checks/grade.py \
    --case "$d" \
    --workspace "benchmark/task-definition/reports/$c/workspace"
done
```

Times are inflated by running three cases at once. Use `--jobs 1` for clean
timings.

## If this is picked up again

The one change with evidence behind it is to generate the state file with a
script instead of the model writing YAML. That removes the missing-id, pending
stage, and invalid-YAML failures in one move. Everything else in the workflow
should stay frozen until that is measured.
