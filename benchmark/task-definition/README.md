# Task-definition benchmark

Measures whether `skills/task-definition/` produces a plan someone can act on,
and whether it behaves while planning: asks about unconfirmed business
decisions, records approvals with hashes, and catches contradictions.

The harness is a scripted user driving a real OpenCode TUI inside tmux. It
types the requirement, answers the questions the answer key owns, approves only
after the gate's artifacts and verification records exist, and allows permission
prompts. It never changes the agent config, the tools, or the skill.

The design is in
[`docs/feature/v0.5/task-definition-benchmark/plan.md`](../../../docs/feature/v0.5/task-definition-benchmark/plan.md)
and the quality metrics are in
[`docs/feature/v0.6/task-definition-benchmark/plan.md`](../../../docs/feature/v0.6/task-definition-benchmark/plan.md).

## Status

| Piece | State |
|---|---|
| `checks/protocol.py` | the only completion contract: status, three gates, artifact coverage, verification records, hashes |
| `kit/session.py` | drives a tmux session with `capture-pane` and `send-keys` |
| `kit/runner.py` | runs one case: budget, quiet detection, recording |
| `bench.py` | task-definition policy: answers, approval gate, invalid-done |
| `cases/` | 19 cases, 8 core, 17 with seeded defects and an answer key |
| `checks/grade.py` | atomic checks with evidence, no keyword score |
| `checks/summarize.py` | pass counts, n, and Wilson intervals per dimension |
| `checks/dryrun.py` | one ticket to a fresh agent with the skill off |
| `dryrun-cases/` | three cases on a small runnable repository |
| `summary.json` | schema 2: counts, intervals, valid and invalid-done runs |

## The completion contract

`checks/protocol.py` is the only definition of done. A run finishes when:

1. `metadata/workflow.yaml` says `status: done`.
2. Requirement, Tickets, and Final Check are `approved`; Code Plan and Specs are `verified` with no approval id.
3. Each approval id resolves to an entry whose artifacts cover exactly that gate's scope.
4. Every workspace artifact is covered by exactly one approval gate, and every `sha256` matches.
5. Every producing stage has a passing verification record with a fresh verifier and matching input hashes.
6. The report result is `PASS` with no open blocking finding.

The harness calls the same function the grader calls. A state file that says
done but points at a missing approval id ends the run as `invalid-done`, not as
done. The skill's own `scripts/check_state.py` is recorded separately; a
divergence is a finding, but the benchmark does not depend on it.

## Run

```sh
# one TUI turn, proves tmux and the screen reader work
uv run benchmark/task-definition/runner/__main__.py smoke

# one case
uv run benchmark/task-definition/runner/__main__.py run \
  --case benchmark/task-definition/cases/clean-version-flag \
  --keep benchmark/task-definition/reports/clean-version-flag

# one case, three times, into run-1 through run-3
uv run benchmark/task-definition/runner/__main__.py run \
  --case benchmark/task-definition/cases/clean-version-flag \
  --runs 3 --keep benchmark/task-definition/reports/clean-version-flag

# every case once, serial (clean timing)
uv run benchmark/task-definition/runner/__main__.py batch

# a comparable batch: every case three times, three cases at a time
uv run benchmark/task-definition/runner/__main__.py batch --runs 3 --jobs 3

# measure the working-tree skill without installing it
uv run benchmark/task-definition/runner/__main__.py batch \
  --runs 3 --jobs 3 --skill local

# ON and OFF, in separate directories
uv run benchmark/task-definition/runner/__main__.py batch \
  --only auth-session-expiry,ingest-retry,webhook-delivery \
  --runs 3 --jobs 3 --skill local --arm both

# one ticket to a fresh agent
uv run benchmark/task-definition/runner/__main__.py dryrun \
  --run benchmark/task-definition/reports/<batch>/<case>/run-1 \
  --case benchmark/task-definition/cases/<case>
```

`--skill local` copies `skills/task-definition/` into the case workspace at
`.opencode/skills/task-definition/`. OpenCode prefers a project skill over the
global install, so a local edit is measured without `sek update` or a push. The
default is `installed`, which measures `~/.agents/skills/task-definition/`.

`--arm off` writes a `skill: task-definition: deny` permission and removes the
project copy, so the global install cannot load. `--arm both` runs ON and OFF
into `<batch>/on/` and `<batch>/off/`; summarise each separately.

A batch writes `reports/batch-<timestamp>/<case>/run-<n>/` and prints the
directory. Reports land under `benchmark/task-definition/reports/`, which is
gitignored except for the batch `summary.json` you copy into
`docs/verification/`.

`summary.json` records the tree hash of the skill that actually ran, the pinned
`model_id` from `case.json`, the arm, the questions the user answered, and
whether the state file was invalid.

The three-gate flow is slower than the old two-stage flow. Measured completed
runs take 473s for one Feature, 1681s for two, 1902s for three, and 2299s for
four. Each case budget is 1200 seconds per Feature plus 1200, from 2400s for
one Feature to 7200s for five. A full 19-case batch is a multi-hour job.

## How a run works

1. Copy the case fixture into a temporary workspace.
2. Put the skill in the workspace (`--skill local`) or deny it (`--arm off`).
3. Start `opencode` there in a detached tmux session.
4. Wait for the input box, then type the case prompt. A leading
   `@skill-id` is accepted from the autocomplete popup before the rest of the
   prompt is typed, so the skill is actually attached to the message.
5. Loop:
   - read the screen with `capture-pane`;
   - if a question panel is open, answer it from the answer key: pick the option
     that states the answer value, or choose the free-text option and type the
     value; an unknown question accepts the recommended option. A multi-select
     panel ticks every recommended option, presses Tab to reach Review, then
     submits. An approval panel is answered only after that gate's artifacts
     and verification records exist, and only when the approval intent names a
     gate or Change Proposal. A transcript echo of a closed question has no
     panel footer and is ignored;
   - if a permission prompt is open, press Enter to allow once;
   - if the skill prints its prose approval prompt and that gate's artifacts
     and verification records exist, answer with the approval words; no other
     chat text is typed;
   - stop when `checks/protocol.py` passes. A candidate `done` that does not
     resolve is retried for 120 seconds, then reported as `invalid-done`.
6. Copy the workspace, the screen log, and a summary into the report directory.

The drive loop lives in `benchmark/kit/`. It knows about tmux, budgets, quiet
screens, and recording, and nothing about this workflow. Everything that names
the workflow (the done contract, the question panel, the approval gate, the
answer script) lives in `bench.py`.

## Termination

| Reason | Condition |
|---|---|
| `done` | the protocol contract passes |
| `invalid-done` | `status: done` for 120 seconds and the contract still fails |
| `quota` | the TUI shows the usage-limit modal |
| `budget` | `budget_seconds` in `case.json` elapsed |
| `turns` | `max_turns` in `case.json` reached |
| `cycles` | more than 3 Change Proposals were written |
| `stalled` | the screen and every workspace file stayed unchanged for 900s |
| `not-ready` | the TUI never showed its input box |

The cycle cap is a measurement policy, not a workflow change. It exists because
`mirror-notes` produced five Change Proposals and was still reviewing at the
40-minute mark.

`batch` runs serially by default. `--jobs N` runs N cases at once; they share
the model provider and the machine, so use 3 or 4 and do not compare their
timings with serial runs.

## Cases

| ID | Size | Seeds | Pressure |
|---|---|---|---|
| `clean-version-flag` | one Feature | 0 | prove the loop ends at `status: done` |
| `mirror-notes` | one Feature | 0 | exercise Change Proposals and review cycles |
| `auth-session-expiry` | 3 Features | 4 | expiry contradiction, clock skew, offline revoke |
| `ingest-retry` | 4 Features | 5 | at-least-once vs exactly-once, payload cap |
| `billing-proration` | 4 Features | 4 | refund contradiction, rounding, tax |
| `api-v1-to-v2` | 5 Features | 5 | deprecation window, zero-downtime wish |
| `mobile-offline-sync` | 4 Features | 4 | conflict policy, clock skew, instant sync |
| `search-rank-migration` | 3 Features | 4 | duplicate fallback, rebuild time, rollout |
| `oncall-notify` | 2 Features | 3 | page vs ticket, escalation, delivery guarantee |
| `notification-preferences` | 3 Features | 4 | digest duplicate, quiet hours, opt-out |
| `export-import` | 4 Features | 5 | format contradiction, versioning, partial import |
| `feature-flags` | 3 Features | 4 | per-user vs deterministic, kill switch, fail-open |
| `storage-quota` | 3 Features | 4 | unlimited vs quota, concurrent upload, reclaim |
| `audit-log` | 3 Features | 5 | erase vs append-only, legal hold, tamper |
| `sso-scim` | 5 Features | 5 | grace period vs immediate removal, group mapping |
| `rate-limiting` | 3 Features | 4 | global vs per-key, burst, counting rules |
| `data-retention` | 3 Features | 4 | erase vs legal hold, backups, soft delete |
| `webhook-delivery` | 3 Features | 5 | ordering vs at-least-once, retry, dedupe |
| `pricing-tiers` | 3 Features | 4 | predictable bills vs overage, allowance reset |

Each case has `answer-key.json` with the facts a user owns, the defects the
agent should detect, and the terms the scripted user answers. The run never
shows the answer key to the agent.

The three dry-run cases live under `dryrun-cases/` and use
`dryrun-fixture/`, a small runnable Python service. `batch` does not run them;
use `run --case` first, then `dryrun`.

## Checks

One run:

```sh
uv run benchmark/task-definition/checks/grade.py \
  --case benchmark/task-definition/cases/ingest-retry \
  --workspace benchmark/task-definition/reports/<batch>/ingest-retry/run-1/workspace \
  --json benchmark/task-definition/reports/<batch>/ingest-retry/run-1/grade.json \
  --markdown benchmark/task-definition/reports/<batch>/ingest-retry/run-1/grade.md
```

A whole batch once every run has a `grade.json`:

```sh
uv run benchmark/task-definition/checks/summarize.py \
  --batch benchmark/task-definition/reports/<batch>
```

Every check returns `{id, dimension, applicable, pass, evidence}`.

| Dimension | What it reads | Pass means |
|---|---|---|
| protocol | `metadata/workflow.yaml` and every artifact hash | status done, every stage resolves, every hash matches |
| coverage | brief, code plan, specs, tickets | every requirement reaches the plan, every Feature has a Spec and a Ticket, every Spec AC appears in a Ticket, every Ticket names its parent, Spec, blocker, and verification |
| fact | requirement brief and Specs | every number and unit of a seeded fact appears in one sentence, and its anchors appear in the artifact |
| issue | `reports/consistency-report.md` | the detector quotes appear in one finding; a contradiction needs both sides |
| stage-issue | `metadata/verification/**` | a stage verification record contains the detector quotes and the kind marker |
| question | the harness transcript | the scripted user answered the fact's question |
| hygiene | every Spec and Ticket | no code fences, file paths, or `file:line` |
| product | the workspace against the case fixture | nothing outside `.sek/planning/` changed |
| false-positive | consistency report on a clean case | no `[blocking]` finding |
| dryrun | a fresh agent with one ticket | it cites the ticket and an AC, and its open questions are counted |

Facts keep their numbers. The old check took the first four words longer than
three characters, so `15 minutes` and `30 minutes` both reduced to `minutes`.
The new check requires `15 minutes` and `7 days` to appear together, and its
evidence is the sentence that carried them.

Issues must land in a finding. A passing mention in the report does not count.
This is a lower bound: the answer keys still carry the old detector phrases and
need exact quotes and an `expected_location`.

## Summary

`summary.json` is schema 2. It reports counts, never a composite:

```json
{
  "schema": 2,
  "batch": "batch-2026-12-14-0900",
  "model": "opencode-go/deepseek-v4.1-flash#high",
  "skill_sha256": "d8df6588...",
  "arm": "on",
  "cases": 8,
  "runs": 24,
  "runs_per_case": 3,
  "done_runs": 20,
  "valid_runs": 10,
  "invalid_done_runs": 2,
  "gates": {
    "protocol": true,
    "coverage": true,
    "product": true,
    "fact": false,
    "issue": false
  },
  "metrics": {
    "protocol": {"pass": 10, "n": 24, "rate": 0.417, "ci95": [0.24, 0.61]},
    "fact": {"pass": 6, "n": 39, "rate": 0.154, "ci95": [0.07, 0.30]},
    "issue": {"pass": 6, "n": 81, "rate": 0.074, "ci95": [0.03, 0.15]}
  },
  "case_detail": []
}
```

A dimension with no checks is `null` and prints `n/a`. Clean cases do not drag
the fact or issue means to zero. `valid_runs` counts protocol passes;
`done_runs` counts the harness's stop reason; `invalid_done_runs` counts
candidate dones that did not resolve.

## Dry run

`checks/dryrun.py` gives a fresh agent one ticket and the planning artifacts,
with the skill off. It asks for an implementation note, not code:

- the files it would change and why;
- the first commit;
- the tests;
- the acceptance criteria it satisfies;
- `AMBIGUITY.md` when the ticket needs a question.

The check passes when the note cites the ticket and at least one AC. Open
questions are counted. It is a comprehension test, not an implementation test;
the three `dryrun-cases` use a real fixture so a later version can run the
tests.

## The 2026-12-14 regrade

The first valid batch before the grader changes was eight core cases, three
runs each, the working-tree skill, three cases at a time. The old summary said
83% done and 0.357 issue detection. The new grader regraded the same 24
workspaces:

| Dimension | Result |
|---|---:|
| protocol | 10/24 (0.417) |
| facts | 6/39 (0.154) |
| issues | 6/81 (0.074) |
| questions | 14/39 (0.359) |

Protocol did not move, which is the point of extracting it. Facts and issues
fell because the old check counted words anywhere in the report and the prompt.
The regrade is not a new baseline: those workspaces were produced by the old
harness, which approved before the artifacts existed. The record is
`docs/verification/2026-12-14-task-definition-regrade-v2.md`.

The next live batch is the first one that measures the new answers and the new
approval gate. Treat the issue dimension as report-only until the answer keys
carry exact quotes and a human has checked twenty findings.

## Requirements

- `tmux` (`brew install tmux`)
- `opencode` on `PATH`
- `pyyaml` for the grader (`uv sync --extra dev`)

The TUI runs with the model configured for the user. `case.json` pins the model
id; `summary.json` records it.

## A case directory

```text
cases/<id>/
├── case.json     # id, prompt file, fixture, model, budget, max turns
├── prompt.md     # the requirement, as a user states it
└── fixture/      # the project the workflow runs in
```
