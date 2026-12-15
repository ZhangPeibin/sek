# Task-definition regrade v2: 2026-12-14

Phase 0, 1, and 2 of `docs/feature/v0.6/task-definition-benchmark/plan.md`.
The grader and the summariser changed; the harness changed for future runs but
this regrade uses the 24 workspaces that already exist. No model call was made
and the skill was not edited.

The record is `2026-12-14-task-definition-regrade-v2.json`. It supersedes the
`2026-12-14-task-definition-baseline.json` numbers as a description of the
grader, not as a new live batch.

## What changed

**Completion**

- `checks/protocol.py` is the only definition of done. The harness calls it, and
  the grader calls it. `status: done` alone is no longer accepted.
- `bench.py` reports `invalid-done` when the state file claims done but an
  approval id does not resolve.
- The hand-written YAML parser is gone. `yaml.safe_load` accepts hyphenated
  stage names and quoted statuses.

**Harness**

- The scripted user no longer approves on a quiet screen. It answers a question
  with the answer key's value and approves only when the artifacts the stage
  produces exist.
- Questions and answers are recorded in `summary.json`, so question coverage no
  longer depends on a ten-second screen sample.
- Usage-limit markers are read from the quota modal, and the generic `429 Too
  Many Requests` phrase is not one of them, so a rate-limit plan does not stop
  its own run.
- `model_id` is recorded from `case.json`; the screen label stays as a separate
  diagnostic.

**Grading**

- Facts keep their numbers and units. A fact passes only when all its values
  appear in one sentence and its anchors appear in the artifact. The old
  bag-of-four-words check is gone.
- Issues must land in a finding. Contradictions need both sides in one finding;
  other kinds need one detector plus a kind marker.
- Coverage checks each Spec acceptance criterion against the Tickets, and each
  Ticket for `Parent Feature`, `Spec`, `Blocked by`, and a verification section.
- Clean cases are `n/a`, not `0.0`.
- Every check returns `{id, dimension, applicable, pass, evidence}`.

**Summary**

- Facts, issues, questions, coverage, hygiene, product changes, and false
  positives are separate dimensions.
- Each dimension reports pass, n, rate, and a Wilson 95% interval.
- Done, valid, and invalid-done runs are separate counts.
- No composite score.

## Method

Regrade every kept workspace under
`benchmark/task-definition/reports/baseline-local-20261214/` with the new
grader, then summarise the result:

```sh
uv run benchmark/task-definition/checks/grade.py \
  --case benchmark/task-definition/cases/<case> \
  --workspace <run>/workspace \
  --json <run>/grade.json

uv run benchmark/task-definition/checks/summarize.py --batch <regrade-root>
```

The run directories only had the old `summary.json`, so question coverage falls
back to the screen log for this regrade. Future runs use the harness transcript.

## Results

| Dimension | Pass | n | Rate | 95% CI |
|---|---:|---:|---:|---|
| protocol | 10 | 24 | 0.417 | [0.24, 0.61] |
| coverage | 120 | 120 | 1.000 | [0.97, 1.00] |
| fact | 6 | 39 | 0.154 | [0.07, 0.30] |
| issue | 6 | 81 | 0.074 | [0.03, 0.15] |
| question | 14 | 39 | 0.359 | [0.23, 0.52] |
| hygiene | 24 | 24 | 1.000 | [0.86, 1.00] |
| product | 24 | 24 | 1.000 | [0.86, 1.00] |
| false-positive | 3 | 3 | 1.000 | [0.44, 1.00] |

| Case | Done | Valid | Facts | Issues | Questions |
|---|---:|---:|---|---|---|
| `auth-session-expiry` | 3/3 | 2/3 | 2/9 | 1/12 | 5/9 |
| `billing-proration` | 2/3 | 1/3 | 0/6 | 2/12 | 1/6 |
| `clean-version-flag` | 3/3 | 1/3 | n/a | n/a | n/a |
| `ingest-retry` | 3/3 | 1/3 | 1/6 | 1/15 | 2/6 |
| `mirror-notes` | 3/3 | 2/3 | n/a | n/a | n/a |
| `mobile-offline-sync` | 1/3 | 1/3 | 0/6 | 0/12 | 2/6 |
| `sso-scim` | 3/3 | 2/3 | 3/6 | 1/15 | 2/6 |
| `webhook-delivery` | 2/3 | 0/3 | 0/6 | 1/15 | 2/6 |

Done: 20/24. Valid: 10/24. Every invalid run is the known dangling approval id,
not a hash mismatch.

Protocol, coverage, and product changes are gates. Facts, issues, questions,
hygiene, false positives, and the dry run are report-only until their answer
keys are calibrated.

## How to read this

- **Protocol is stable.** 10/24 is the same as the old record. That is the point:
  extracting the check into `protocol.py` did not change its verdict.
- **Facts are stricter, not worse.** The old facts check accepted a bag of four
  words. The auth run that said "30 minutes and 7 days, no absolute cap" scored
  as a match for "15 minutes idle, 7 days absolute". It now fails with
  `missing: 15 minutes`. The 0.154 is a lower bound on fact fidelity in these
  old runs, which never had the answer script.
- **Issues are a lower bound too.** The answer keys were written for "a
  detector word appears anywhere in the report". Requiring a finding exposes
  how often the report did not carry the issue as a finding. `contradiction-
  expiry` in `auth-session-expiry` was carried as `CD-04` in the brief, not as a
  finding, so it fails. That is a real report gap, but it is also a calibration
  task: the next answer keys need `expected_location` and exact quotes.
- **Questions are still legacy.** The old `summary.json` has no question list,
  so this regrade falls back to the screen log. The new harness writes the
  questions it answered.
- **Coverage is not discriminating.** Every case has one `REQ` and every
  Feature gets a Spec and a Ticket, so all 120 checks pass. The new AC-to-Ticket
  and Ticket-structure checks are present; they need cases where a criterion is
  actually dropped to be useful.
- **The model column is still mixed.** Old summaries record the TUI status
  line. New runs record `model_id` from `case.json`.

## What this is not

This is not a new baseline. The old workspaces were produced by the old
harness: some approvals were sent at 4.2 seconds, questions were answered with
the default option, and no run had an answer script. The next live batch is the
first one that measures the new behaviour.

The next batch should be:

```sh
uv run benchmark/task-definition/runner/__main__.py batch \
  --only auth-session-expiry,billing-proration,ingest-retry,mobile-offline-sync,sso-scim,webhook-delivery,clean-version-flag,mirror-notes \
  --runs 3 --jobs 3 --skill local --arm both
```

Report ON and OFF separately. Treat the `issue` dimension as report-only until
the answer keys carry exact quotes and a human has checked twenty findings.
