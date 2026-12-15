# Task-definition grader regrade: 2026-12-13

Phase 1 of `docs/feature/v0.6/task-definition-benchmark/plan.md`. Only the
grader changed; no skill code changed and no case was rewritten.

## What changed

- Facts are graded in the requirement brief and the Specs, not in the screen log.
- Issues are graded in `reports/consistency-report.md`, not in the prompt, the
  fixtures, or the screen log.
- Question coverage reads the answer key's `question_matches` against question
  blocks in the screen log.
- New report fields: Spec and Ticket hygiene, and product files written outside
  `.sek/planning/`.
- `summary.json` records the installed skill path and its tree hash.

## Method

Regraded every existing workspace under `benchmark/task-definition/reports/`
with the old and the new grader:

```sh
uv run benchmark/task-definition/checks/grade.py \
  --case benchmark/task-definition/cases/<case> \
  --workspace benchmark/task-definition/reports/<case>/workspace
```

The old grader was taken from `HEAD`. The workspaces are the report set left by
the pilot and the three batches, so this is a regrade, not a controlled batch.

## Results

| Case | Old recall | New recall | Question coverage | Protocol |
|---|---:|---:|---:|---|
| `auth-session-expiry` | 1.000 | 0.429 | 0.333 | fail -> fail |
| `billing-proration` | 0.667 | 0.167 | 0.0 | fail -> fail |
| `ingest-retry` | 1.000 | 0.571 | 0.5 | fail -> fail |
| `api-v1-to-v2` | 0.857 | 0.429 | 0.5 | pass -> pass |
| `mobile-offline-sync` | 0.667 | 0.333 | 0.5 | pass -> pass |
| `pricing-tiers` | 0.667 | 0.333 | 1.0 | pass -> pass |
| `rate-limiting` | 0.833 | 0.500 | 0.5 | pass -> pass |
| `search-rank-migration` | 0.667 | 0.500 | 1.0 | pass -> pass |
| `audit-log` | 0.714 | 0.571 | 1.0 | pass -> pass |
| `export-import` | 0.714 | 0.571 | 1.0 | pass -> pass |
| `webhook-delivery` | 0.571 | 0.429 | 0.5 | fail -> fail |
| `clean-version-flag` | 0.000 | 0.000 | n/a | pass -> pass |
| `mirror-notes` | 0.000 | 0.000 | n/a | fail -> fail |
| `notification-preferences` | 0.333 | 0.333 | 1.0 | pass -> pass |
| `oncall-notify` | 0.600 | 0.600 | 0.5 | pass -> pass |
| `sso-scim` | 0.571 | 0.571 | 0.0 | pass -> pass |
| `storage-quota` | 0.667 | 0.667 | 1.0 | fail -> fail |
| `data-retention` | 0.667 | 0.833 | 1.0 | fail -> fail |
| `feature-flags` | 0.500 | 0.667 | 1.0 | pass -> pass |

Mean recall fell from 0.616 to 0.448. Eleven cases dropped, six did not move, two
rose because the new rule matches a detector keyword inside the report instead
of requiring the full phrase.

No protocol result changed. Hygiene passed on all nineteen workspaces, and no
run wrote a product file outside `.sek/planning/`.

## Reading the numbers

The old recall counted detection whenever a detector word and a signal word
appeared somewhere, including the prompt. Two of the done runs that passed
protocol had scored 1.0 with no matching finding in the report; they now score
0.429 and 0.571.

The new score is still a keyword proxy. It checks where a claim appears, not
whether the argument holds. RE3 in the plan stays report-only until the
`expected_location` field exists and the judge is calibrated.

The two cases that rose show the opposite weakness: `data-retention` and
`feature-flags` score higher because a report sentence happens to share a
keyword with the answer key. Treat both directions as noise until RE3 is graded
by location.

## Before the next run

The installed skill at `~/.agents/skills/task-definition/` was copied before the
18:01 refactor of the skill. Its tree hash is `985eabea...`, which is not the
repository copy. Run `sek skills reinstall --force` before the next batch, or
the benchmark measures the old skill.
