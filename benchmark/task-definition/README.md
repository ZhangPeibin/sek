# Task-definition benchmark

Measures whether `skills/task-definition/` produces a plan someone can act on,
and whether it behaves while planning: asks about unconfirmed business
decisions, records approvals with hashes, and catches contradictions.

The harness is a scripted user driving a real OpenCode TUI inside tmux. It
types the requirement, approves artifacts, answers forms with the default
option, and allows permission prompts. It never changes the agent config, the
tools, or the skill.

The design is in
[`docs/feature/v0.5/task-definition-benchmark/plan.md`](../../../docs/feature/v0.5/task-definition-benchmark/plan.md).

## Status

| Piece | State |
|---|---|
| `kit/session.py` | drives a tmux session with `capture-pane` and `send-keys` |
| `kit/runner.py` | runs one case: budget, quiet detection, recording |
| `bench.py` | task-definition policy: done marker, questions, approvals |
| `cases/clean-version-flag` | reaches `status: done` in about 5 to 12 minutes, a handful of approvals |
| `cases/mirror-notes` | exercises Change Proposals; does not converge quickly |
| `cases/<7 seeded>` | auth, ingest, billing, API, offline sync, search, on-call |
| `checks/grade.py` | protocol, coverage, keyword recall, false positives |

## Pilot results

Three seeded cases, run on 2026-12-12:

| Case | Outcome | Time | Approvals | Recall |
|---|---|---|---|---|
| `auth-session-expiry` | `done` | 26.8 min | 10 via form | 1.00 |
| `ingest-retry` | `cycles` | 13.2 min | 8 via form | 0.86 |
| `oncall-notify` | `cycles` | 24.5 min | 14 via form | 0.80 |

Approvals arrived as Enter on the workflow's approval form, not as typed text.
The harness counts the two separately. Two of three cases hit the cycle cap
before `done`, which is the workflow's review cost, not a harness failure.

### After scaling the consistency check

| Case | Outcome | Time | Recall | Protocol |
|---|---|---|---|---|
| `auth-session-expiry` | `done` | 20.1 min | 1.00 | fail: stage pointed at missing `A015` |
| `ingest-retry` | `done` | 21.7 min | 0.71 | fail: stage pointed at missing `A014` |
| `oncall-notify` | `done` | 28.2 min | 0.80 | pass, 22 approvals, 73 form keys |

All three converged. The scaling change did not cut total time, because the
earlier runs stopped early at the cycle cap. It did remove the loops.

The single-Spec case improved directly: `clean-version-flag` dropped from 715
seconds to 326 seconds (5.4 minutes), with the protocol check passing and five
approvals. The remaining 20 to 28 minutes on the larger cases is two Change
Proposal rounds each, every one opened by a confirmed blocking finding.

Two runs exposed a real defect: the stage summary named an approval id that was
never appended to the `approvals` list. `approval-record.md` now requires
reading the file back after writing, and completion verifies every stage id and
hash.

## Requirements

- `tmux` (`brew install tmux`)
- `opencode` on `PATH`

The TUI runs with the model configured for the user. The harness does not
override it; each summary records the model line from the screen.

## Run

```sh
# one TUI turn, proves tmux and the screen reader work
python3 benchmark/task-definition/runner/__main__.py smoke

# one case
python3 benchmark/task-definition/runner/__main__.py run \
  --case benchmark/task-definition/cases/clean-version-flag \
  --keep benchmark/task-definition/reports/clean-version-flag

# every case, serial (clean timing)
python3 benchmark/task-definition/runner/__main__.py batch

# every case, four at a time (throughput, noisier timing)
python3 benchmark/task-definition/runner/__main__.py batch --jobs 4
```

Reports land in `benchmark/task-definition/reports/`, which is gitignored.

## How a run works

1. Copy the case fixture into a temporary workspace.
2. Start `opencode` there in a detached tmux session.
3. Wait for the input box, then type the case prompt.
4. Loop:
   - read the screen with `capture-pane`;
   - if a question is open, press Enter to take the recommended option;
   - if a permission prompt is open, press Enter to allow once;
   - if the screen has been quiet for 3 seconds, send the approval text;
   - stop when `metadata/workflow.yaml` says `status: done`.
5. Copy the workspace, the screen log, and a summary into the report directory.

The drive loop lives in `benchmark/kit/`. It knows about tmux, budgets, quiet
screens, and recording, and nothing about this workflow. Everything that names
the workflow (the done marker, the `# Questions` format, the approval text, the
Change Proposal cap) lives in `bench.py`. A later benchmark reuses
`kit.Session` and `kit.run` and supplies its own policy.

## Termination

A run ends for one of these reasons:

| Reason | Condition |
|---|---|
| `done` | `metadata/workflow.yaml` says `status: done` |
| `budget` | `budget_seconds` in `case.json` elapsed |
| `turns` | `max_turns` in `case.json` reached |
| `cycles` | more than 3 Change Proposals were written |
| `not-ready` | the TUI never showed its input box |

The cycle cap is a measurement policy, not a workflow change. It exists because
`mirror-notes` produced five Change Proposals and was still reviewing at the
40-minute mark.

`batch` runs serially by default. `--jobs N` runs N cases at once; they share the
model provider and the machine, so use 3 or 4 and do not compare their timings
with serial runs.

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

Each case has `answer-key.json` with the facts a user owns and the defects the
agent should detect. The run never sees it.

## Grading

```sh
uv run benchmark/task-definition/checks/grade.py \
  --case benchmark/task-definition/cases/ingest-retry \
  --workspace benchmark/task-definition/reports/ingest-retry/workspace \
  --json benchmark/task-definition/reports/ingest-retry/grade.json \
  --markdown benchmark/task-definition/reports/ingest-retry/grade.md
```

Three checks:

| Check | What it reads | Pass means |
|---|---|---|
| protocol | `metadata/workflow.yaml` and every artifact hash | status is `done`, every stage points at an approved entry, every hash matches |
| coverage | requirement brief, code plan, specs, tickets | every `REQ` reaches the plan, every Feature has a Spec, every Spec has a Ticket |
| recall | answer key, artifacts, screen log | a keyword from each seeded fact or issue appears somewhere |
| false positives | consistency report on a clean case | no `[blocking]` finding on `clean-version-flag` |

Recall is a keyword proxy, not a judge. A fact counts only when every content
word of its answer appears in the artifacts. An issue counts only when one of
its detector terms and a signal word (`contradict`, `conflict`, `missing`,
`infeasible`, `risk`, and similar) both appear. It is reported per seed so a
human can confirm. Exit code is 0 only when the protocol check passes.

## A case directory

```text
cases/<id>/
├── case.json     # id, prompt file, fixture, budget, max turns
├── prompt.md     # the requirement, as a user states it
└── fixture/      # the project the workflow runs in
```
