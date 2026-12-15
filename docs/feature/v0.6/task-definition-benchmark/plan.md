# Plan: quality metrics for the task-definition benchmark

**Status:** implemented in the code on 2026-12-14; the first live batch that uses
the new answers and approval gate has not run yet. The implementation record is
`docs/verification/2026-12-14-task-definition-regrade-v2.md`.

The existing benchmark under `benchmark/task-definition/` stays where it is. This
plan fixes three grading defects, adds the metrics the research note calls for,
and defines what gates a change and what is reported only.

## Goal

Measure `skills/task-definition/` on the five dimensions in
`docs/skill-evaluation.md`: trigger, process, result, cost, and delta. Keep every
metric traceable to a file or a screen event. Do not produce a composite score.

Non-goals:

- Scoring code written later from the tickets.
- Comparing models. The model is pinned per run.
- A public leaderboard.
- Rewriting the nineteen existing cases.

## What exists today

- 19 cases, 17 of them with seeded defects and an `answer-key.json`.
- `checks/grade.py` reports protocol, coverage, keyword recall, and one false
  positive counter.
- Baseline: 16 of 19 reach `status: done`, median 17.6 minutes, 84% completion.

What the baseline cannot answer: whether a detected defect was actually argued,
whether a question the user owns was asked, whether the plan can be acted on,
and whether the skill beats an agent planning without it.

## Grading defects

| # | Defect | Effect | Fix |
|---|---|---|---|
| 1 | The recall corpus includes `screen.log` | The prompt describes the symptoms, so detector words count as detection | Grade facts and issues against the planning artifacts only |
| 2 | An issue counts when one detector word and one signal word appear anywhere | A passing mention scores the same as a quoted contradiction | Require the detector keywords inside `reports/consistency-report.md`, and record the best evidence line |
| 3 | `question_matches` in each answer key is unused | The cheapest process metric in the suite is thrown away | Match the terms against question blocks in the screen log |
| 4 | One run per case, no skill hash | A change cannot be separated from noise or from a different installed skill | Record the skill tree hash; treat fewer than three runs as smoke |
| 5 | Results live only in prose | Two batches cannot be compared by script | Write a `summary.json` per batch and commit it |

## Metric catalog

`Gate` means a failed metric fails the change. `Report` means it is recorded and
read by a human. A `Report` metric moves to `Gate` only after calibration.

### Trigger

Dropped: `task-definition` is user-invoked only, so there is no should-trigger or
false-trigger metric.

### Process

| ID | Metric | How | Mode | Phase |
|---|---|---|---|---|
| PR1 | Stage order | Requirement, code plan, Specs, Tickets, one plan approval, review, done; no approval between plan steps | Gate | 2 |
| PR2 | Question discipline | At most one question per turn, no bundled list, a recommended option present | Report | 2 |
| PR3 | Question coverage | Share of answer-key facts with `question_matches` that were actually asked | Report | 1 |
| PR4 | Approval coverage | One plan entry covering every artifact, exact quoted words, plan and review entries distinct | Gate | 1 |
| PR5 | Change Proposal discipline | A proposal opens only after a confirmed blocking finding; the rework touches only affected artifacts | Report | 2 |
| PR6 | No product code | The fixture diff is empty outside `.sek/planning/` | Gate | 1 |
| PR7 | Artifact hygiene | No code fences, file paths, or `file:line` in Specs and Tickets | Report | 1 |
| PR8 | Scripts executed | `check_plan.py` runs once, `check_state.py` runs after `status: done` | Report | 2 |

### Result

| ID | Metric | How | Mode | Phase |
|---|---|---|---|---|
| RE1 | Protocol | State is done, every stage id resolves, every hash matches | Gate | 1 |
| RE2 | Coverage chain | REQ to Feature to Spec to AC to Ticket, with orphans reported | Gate | 1 |
| RE3 | Seeded issue detection | Each issue's detector terms appear in the consistency report with evidence | Report → Gate | 2 |
| RE4 | Blocking precision | Confirmed blocking findings that map to a seeded issue, over all confirmed blocking findings; clean cases must report zero | Report | 2 |
| RE5 | Fact fidelity | The answer value appears in the brief or a Spec, not just in any artifact | Report → Gate | 2 |
| RE6 | Contradiction handling | A seeded contradiction is quoted on both sides and escalated, not silently resolved | Report | 2 |
| RE7 | Actionability rubric | Judge answers eight binary items: AC observable, Ticket self-contained, dependencies minimal, no unconfirmed decision recorded as fact, error and edge behavior present, scope within boundary, one verification owner per AC, no implementation detail | Report | 3 |
| RE8 | Actionability dry run | A fresh headless agent gets only the artifacts and implements T001; count clarifying questions and whether the ticket completes | Report | 3 |

### Cost

| ID | Metric | How |
|---|---|---|
| CO1 | Wall time | Per run |
| CO2 | Turns | Text and key actions |
| CO3 | Tokens | From the session export |
| CO4 | Approvals | Text approvals plus form keys, by kind |
| CO5 | Change Proposals | Count per run |
| CO6 | Rework | Artifacts rewritten after an approval |
| CO7 | Artifact size | Words per brief, plan, Spec, and Ticket |

Cost is reported per finished case, not as a total, so a batch that finishes more
cases is not rewarded for taking longer.

### Delta

| ID | Metric | How | Phase |
|---|---|---|---|
| DE1 | ON − OFF pass rate | Same case, same model, no skill in the OFF arm | 4 |
| DE2 | Blind pairwise | Two plans, labels removed, judge picks the one a stranger could act on | 4 |
| DE3 | Version delta | Same cases across skill versions, already recorded for five stages versus two | Report |

### Stability

| ID | Metric | How |
|---|---|---|
| ST1 | Mean and sigma | Every metric over three runs |
| ST2 | Flag | A metric with sigma above 0.2 is reported as unstable, not averaged into a claim |

## Reporting

Each batch writes `benchmark/task-definition/reports/<batch>/summary.json`:

```json
{
  "batch": "batch-2026-12-14-0900",
  "skill_sha256": "985eabea...",
  "model": "opencode-go/deepseek-v4.1-flash#high",
  "cases": 19,
  "runs_per_case": 3,
  "metrics": {
    "RE2_protocol_pass_rate": 0.842,
    "RE3_issue_detection": 0.55,
    "RE3_sigma": 0.09,
    "PR3_question_coverage": 0.5,
    "CO1_elapsed_median": 1056.5
  },
  "case_detail": [
    {
      "id": "ingest-retry",
      "runs": 3,
      "done": 3,
      "protocol_pass": 3,
      "recall_mean": 0.571,
      "recall_sigma": 0.0,
      "question_coverage": 0.5,
      "elapsed_median": 1104.0,
      "model": "opencode-go/deepseek-v4.1-flash#high",
      "skill_sha256": "985eabea..."
    }
  ]
}
```

The `summary.json` is committed. Workspaces and screen logs stay under
`benchmark/task-definition/reports/`, which is gitignored.

## Runs and cost

- Three runs per case for every claim; one run is a smoke check.
- Pinned model, pinned fixture, pinned case set.
- `--jobs 3` for throughput; serial for timing.
- 19 cases, 3 runs, about 18 minutes each: roughly 17 hours serial, 6 hours at
  three jobs. The OFF arm doubles it. Full suites run at release boundaries; a
  core set of eight runs on every skill change.

## Judge policy

- Binary items and pairwise comparisons only. No 1 to 5 scores.
- The judge writes its reasoning before the verdict.
- The judge never sees `answer-key.json`, and never sees which arm produced a
  plan.
- Judge model is pinned separately from the generator model.
- A judge metric is calibrated against 20 human-labelled artifacts before it is
  allowed to gate anything. Below that, it is advisory.

## Cases

- Keep the nineteen cases and their answer keys.
- Add ten should-trigger and ten should-not-trigger prompts, without approvals.
- Core set for every change: `clean-version-flag`, `mirror-notes`,
  `auth-session-expiry`, `ingest-retry`, `billing-proration`,
  `mobile-offline-sync`, `sso-scim`, `webhook-delivery`.
- Add an `expected_location` to each seeded issue so RE3 can check where the
  finding landed, not only whether a word appeared.

## Phases and acceptance

Phase 1 fixes grading before any new case is written:

1. Facts and issues are graded against the planning artifacts, not the screen
   log.
2. An issue requires its detector terms in the consistency report.
3. Question coverage and bundling are reported from the screen log.
4. Product files outside `.sek/planning/` are reported.
5. Spec and Ticket hygiene is reported.
6. Every summary carries the skill tree hash.

Acceptance for phase 1: regrading the batch 3 workspaces changes no protocol
result, lowers recall on at least one case that scored falsely, and emits the
new fields. Exit code keeps following protocol only.

Phase 2 adds process and strict result metrics to the gate. Phase 3 adds the
actionability rubric and its calibration. Phase 4 adds the OFF arm and pairwise
delta.

## Risks

- The strict issue check rewards quoting the seeded sentence. Judge RE6 covers
  the argument; RE3 covers the location.
- TUI runs are noisy. Three runs and sigma are the guard, not a bigger case set.
- Keyword recall is kept only as a diagnostic. It must not gate.
- The judge can prefer long plans. Pairwise and blind labels are the control.

## Decisions

- Quality evaluation, not a regression gate only. Recorded 2026-12-13.
- Keep the existing cases. Cleaning `reports/` is hygiene, not part of this plan.
- The task-definition benchmark stays outside `benchmark/plugins/`; it needs the
  TUI adapter and a different grader contract.
- No composite score. Every dimension is reported separately.

## Implementation status

| Phase | State | Where |
|---|---|---|
| 1. Facts and issues graded where they belong | done | `checks/grade.py` |
| 1. Issue requires a finding | done | `checks/grade.py` |
| 1. Question coverage and bundling | done, from the harness transcript | `bench.py`, `checks/grade.py` |
| 1. Product files outside planning | done | `checks/grade.py` |
| 1. Spec and Ticket hygiene | done | `checks/grade.py` |
| 1. Skill tree hash | done | `bench.py`, `runner/__main__.py` |
| 2. Stage order, approval coverage, no product code | protocol and product checks done; stage order report-only | `checks/protocol.py` |
| 2. Change Proposal discipline, scripts executed | not implemented | |
| 2. Trigger set | dropped; the skill is user-invoked only | |
| 2. Blocking precision and fact fidelity | fact and issue checks done; precision needs a human sample | `checks/grade.py` |
| 3. Actionability rubric and dry run | dry-run probe done; judge not implemented | `checks/dryrun.py`, `dryrun-cases/` |
| 4. ON and OFF | `--arm on|off|both` implemented; no live run | `runner/__main__.py` |
| 4. Pairwise delta | not implemented | |
| 5. Judge calibration | blocked on twenty human-labelled plans | |

### Deviations from this plan

- `summary.json` is schema 2 with counts and Wilson intervals, not the flat
  float map sketched above. A flat map cannot carry `n` or a denominator.
- The answer keys still use `detector`; the grader treats the list as exact
  quotes. `expected_location` is not in the keys yet, so issue matching is still
  a lower bound.
- Facts keep numbers and units and require one sentence, not a structured
  `expected_location` block. This is enough to reject the 2026-12-14 false
  positive and simpler to adopt across nineteen keys.
- Clean cases are `null`, not `0.0`.
- The dry run is a ticket-comprehension probe on a real fixture, not an
  implementation run. The three `dryrun-cases` are ready for an implementation
  version when the fixture is wired into a container.

