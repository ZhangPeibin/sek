# Task-definition v3 single-run coverage

**Date:** 2026-12-17
**Skill:** working tree `skills/task-definition/` via `--skill local`, tree sha256 `9641843201298c4bd705bd877a17db59f43f0e5ed145c10eb95a46b10dc92aa9`
**Model:** `opencode-go/deepseek-v4.1-flash#high`
**Cases:** all 19

## Setup

This is a coverage pass under the rewritten v3 policy described in
`docs/verification/2026-12-16-task-definition-benchmark-rewrite.md`. Each case
ran once. Rounds 14 and 15 used `--jobs 3`; their timings are not comparable
with serial runs. These counts are not a baseline: a single run per case is
too noisy for rate comparisons.

Coverage order and fixes made during the pass:

- The first four cases (`clean-version-flag`, `oncall-notify`, `ingest-retry`,
  `auth-session-expiry`) validated the rewritten policy and the
  `@task-definition` mention popup fix.
- Round 14 ran the remaining 15 cases: 9 completed, 6 stopped. Two stops were
  an over-broad approval check ("approved customer deletion", "Approve these
  seams"); one was a multi-select checkbox panel; `pricing-tiers` ran out of
  a 4800s budget after planning 5 Features; `webhook-delivery` hit the
  provider monthly quota; `billing-proration` reached the cycle cap of 3
  Change Proposals.
- Commit `6a8d5ce` narrows approval detection to a gate object (Requirement,
  Plan, Report, Change Proposal, CP-nnn), adds multi-select support (tick all
  recommended checkboxes by digit key, Tab to Review, Enter to submit), and
  raises `pricing-tiers` to a 7200s budget.
- Round 15 reran the five fixed or quota-blocked cases: all five completed.

## Results

| Case | Round | Result | Time | Grade |
|---|---:|---|---:|---:|
| `clean-version-flag` | 12 | `done` | 473s | 9/9 |
| `oncall-notify` | 6 | `done` | 1681s | 11/18 |
| `ingest-retry` | 10 | `done` | 2299s | 13/22 |
| `auth-session-expiry` | 13 | `done` | 1902s | 16/22 |
| `api-v1-to-v2` | 14 | `done` | 2365s | 12/22 |
| `mirror-notes` | 14 | `done` | 904s | 8/8 |
| `data-retention` | 14 | `done` | 1200s | 14/20 |
| `notification-preferences` | 14 | `done` | 1029s | 12/20 |
| `mobile-offline-sync` | 14 | `done` | 1319s | 10/20 |
| `feature-flags` | 14 | `done` | 2208s | 13/20 |
| `storage-quota` | 14 | `done` | 1390s | 13/20 |
| `search-rank-migration` | 14 | `done` | 4252s | 13/20 |
| `rate-limiting` | 14 | `done` | 4652s | 13/23 |
| `audit-log` | 15 | `done` | 4492s | 13/22 |
| `export-import` | 15 | `done` | 2072s | 15/22 |
| `sso-scim` | 15 | `done` | 3775s | 13/22 |
| `pricing-tiers` | 15 | `done` | 3623s | 12/20 |
| `webhook-delivery` | 15 | `done` | 3304s | 13/22 |
| `billing-proration` | 14 | `cycles` | 2933s | 14/20 |

18 of 19 cases reached `done` with protocol pass. Every completed case had
all gates recorded and no `invalid-done`. `billing-proration` stopped on the
measurement policy `CYCLE_CAP = 3`: it produced CP-001 through CP-004 and was
still validating Final Check candidates, so it is a Change Proposal-heavy
sample rather than a harness failure.

Facts and questions were perfect on most round-15 cases: `export-import`,
`sso-scim`, and `pricing-tiers` passed 2/2 facts and 2/2 questions;
`webhook-delivery` passed 1/2 facts and 2/2 questions; `audit-log` passed 1/2
facts and 1/2 questions. The `issue` and most `stage-issue` checks remain low
because answer-key seeds are intentionally absent from the prompts and the
runs did not surface them; keep those dimensions report-only until a human
sample validates them.

## Notes

- Provider quota: `webhook-delivery` stopped at 1630s in round 14 with
  `OpenCode Go monthly usage limit reached` (reset 2026-12-26). It completed
  in round 15 once quota was available again.
- `billing-proration` was not rerun: raising or keeping the cycle cap is a
  measurement policy choice.
- Concurrency: rounds 14 and 15 ran 3 cases at once, so per-case times
  include provider and machine contention.
- No skill files changed; the measured skill tree hash stayed
  `9641843201298c4bd705bd877a17db59f43f0e5ed145c10eb95a46b10dc92aa9`.

## Next

A comparable baseline is still pending. Use `--runs 3` per case, serial or
with a fixed `--jobs` value, and summarise with `checks/summarize.py` before
quoting rates.
