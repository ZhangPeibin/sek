# Task-definition baseline: 2026-12-14

> Superseded for grading by
> [`2026-12-14-task-definition-regrade-v2.md`](2026-12-14-task-definition-regrade-v2.md).
> The numbers below were produced by the old bag-of-words grader and the old
> idle-approval harness. The protocol result, 10/24, is the only one that
> survives unchanged.

First valid batch after the grader, the runner, and the harness fixes. Eight core
cases, three runs each, the working-tree skill, three cases at a time.

- Skill: `d8df658846557269cc5d31e8a06789030d902d53d22f972951431033b6718554`
  (the two-stage workflow plus the compacted `check_plan.py`, measured with
  `--skill local`, so no install or push was involved)
- Model: `opencode-go/deepseek-v4.1-flash#high` (pinned in each `case.json`)
- Batch: `benchmark/task-definition/reports/baseline-local-20261214/`
- Summary: `docs/verification/2026-12-14-task-definition-baseline.json`

## Results

| Case | Done | Protocol | Issue detection | Sigma | Question coverage | Median s |
|---|---:|---:|---:|---:|---:|---:|
| `auth-session-expiry` | 3/3 | 2/3 | 0.571 | 0.116 | 0.556 | 1056 |
| `billing-proration` | 2/3 | 1/3 | 0.556 | 0.157 | 0.167 | 1705 |
| `clean-version-flag` | 3/3 | 1/3 | n/a | n/a | n/a | 332 |
| `ingest-retry` | 3/3 | 1/3 | 0.476 | 0.067 | 0.333 | 1456 |
| `mirror-notes` | 3/3 | 2/3 | n/a | n/a | n/a | 551 |
| `mobile-offline-sync` | 1/3 | 1/3 | 0.111 | 0.157 | 0.333 | 1800 |
| `sso-scim` | 3/3 | 2/3 | 0.714 | 0.000 | 0.333 | 1319 |
| `webhook-delivery` | 2/3 | 0/3 | 0.429 | 0.116 | 0.333 | 1538 |

| Batch metric | Value |
|---|---:|
| Done | 20/24 (83%) |
| Protocol pass | 10/24 (42%), or 10/20 among done runs |
| Issue detection | 0.357, sigma 0.077 |
| Question coverage | 0.343 |
| Elapsed median | 1387 s (23 min) |

The four unfinished runs hit the 1800 s budget: `billing-proration` run 3,
`mobile-offline-sync` runs 1 and 2, `webhook-delivery` run 2.

## The dominant defect is bookkeeping

Every one of the ten protocol failures among done runs has the same problem: a
stage says `status: approved` and names an approval id that is not in the
`approvals` list. There were no hash mismatches.

This is the failure class the 2026-12-13 verification predicted. The workflow
writes the state file by hand, and a missing entry leaves a stage pointing at
nothing. `check_state.py` would catch it, but the run reports `status: done`
without it, or ignores its failure.

Plan quality and bookkeeping separate cleanly here: `sso-scim` scores 0.714 on
issue detection and fails protocol twice for a dangling id; `webhook-delivery`
finishes twice and fails protocol both times.

The next skill change with evidence behind it is to generate the state file with
a script instead of the model writing YAML. That removes this failure class and
makes the protocol number meaningful.

## Harness defects found during the run

The first attempt, `baseline-local-20261213`, is not a baseline:

1. The provider weekly quota ran out fourteen seconds into some runs. The
   policy kept sending approval text into a dead session, spent all 120 turns,
   and reported `turns`. Fixed: the policy stops with `reason=quota` when the
   screen shows a usage limit.
2. The workflow writes `status: done` as a candidate before the review is
   approved, and the harness used to stop there. Fixed: a run stops only when
   `status: done` and every stage is approved. The three `clean-version-flag`
   runs from that batch were cut short mid-review.

Both fixes are in `benchmark/task-definition/bench.py`.

## Caveats

- Issue detection and question coverage are keyword proxies. They check where a
  claim appears, not whether the argument holds. Treat the numbers as a signal.
- Three completed runs are one batch at `--jobs 3`. Timing is inflated by
  concurrency; rerun serially for clean timings.
- `clean-version-flag` and `mirror-notes` have no seeded facts or issues, so
  their detection columns are `n/a`.
- Ten of twenty-four runs failed protocol, so the detection and coverage means
  mix finished and broken workspaces. Filter on `protocol_pass` before drawing
  quality conclusions.
