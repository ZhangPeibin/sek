# Task-definition v3 benchmark harness rewrite

**Date:** 2026-12-16
**Skill:** working tree `skills/task-definition/` via `--skill local`, tree sha256 `9641843201298c4bd705bd877a17db59f43f0e5ed145c10eb95a46b10dc92aa9`
**Model:** `opencode-go/deepseek-v4.1-flash#high`
**Cases:** `oncall-notify`, `ingest-retry`

## Setup

The v3 three-gate skill already passed its protocol smoke on 2026-12-15
(`docs/verification/2026-12-14-task-definition-three-gates.md`), but the
scripted user policy in `benchmark/task-definition/bench.py` was still built
around the older two-stage flow: it read questions from transcript text,
split approvals between prose and forms by keyword guesses, and answered chat
messages directly.

The policy was rewritten against the v3 skill's actual interaction surface:

- `bench.py` reads only the active question tool panel (`Questions` box with
  numbered options, select or free-text edit mode) and the permission prompt.
  A panel whose tall prompt clips the footer off the 40-line screen is still
  read from its `Questions` heading. `# Questions` in the transcript without
  a footer is a closed-question echo and is ignored.
- Business decisions match the answer key: pick the option that states the
  value, else choose `Type your own answer` and type the value. A follow-up
  question that reuses a settled fact's words accepts the recommended
  option. Unknown questions accept the recommended option.
- Approval gates (`Requirement`, `Plan`, `Report`) use `checks/protocol.py`
  readiness and approve only after that gate's artifacts and verification
  records exist. A question that merely mentions "change proposal" is not an
  approval. Change Proposal approval requires the named `CP-NNN.md` draft
  file and does not wait for a Final Check report.
- The skill's documented prose approval prompt (`Approval: ... Say yes to
  approve`) is answered with the recorded approval words when the gate is
  ready. No other chat text is typed.
- The runner confirms the prompt actually started the session after cold
  start, ignores spinner animation frames when judging progress, and stops a
  silent run as `stalled` after 900s instead of waiting out the budget.
- The grader now credits contradictions resolved in the requirement brief or
  a Change Proposal, accepts answer-key `stage_markers` for `stage-issue`,
  and folds duration synonyms such as `one week`, `a week`, and `7-day`.

Budgets: `oncall-notify` 1800s to 3600s, `ingest-retry` 1800s to 6000s.

## Results

Both complete runs used the rewritten policy and the fixed runner.

| Round | Case | Result | Time | Protocol | Grade |
|---|---|---|---:|---|---:|
| 6 | `oncall-notify` | `done` | 1681s | pass | 11/18 |
| 10 | `ingest-retry` | `done` | 2299s | pass | 13/22 |
| 12 | `clean-version-flag` | `done` | 473s | pass | 9/9 |
| 13 | `auth-session-expiry` | `done` | 1902s | pass | 16/22 |

Dimension results:

| Dimension | `oncall-notify` | `ingest-retry` |
|---|---|---|
| coverage | all pass | all pass |
| fact | 1/2 | 2/2 |
| question | 1/2 | 2/2 |
| issue | 0/3 | 0/5 |
| stage-issue | 1/3 | 1/5 |
| hygiene | pass | pass |
| product | pass | pass |

All three runs recorded every approval gate and no `invalid-done`.
`oncall-notify` used 19 panel actions and one typed fact answer.
`ingest-retry` used 19 panel actions, two typed fact answers, and approved
two Change Proposals during Final Check before finishing.
`clean-version-flag` used 13 panel actions, accepted the recommended option
on 10 questions, and passed all 9 clean checks including no false blocking
finding. It ran after the runner learned to accept the leading
`@task-definition` mention from the TUI popup; before that fix the skill was
attached only when the model looked it up on its own.
`auth-session-expiry` used 15 panel actions, typed all three fact answers
(`idle-timeout`, `refresh-rotation`, `revoke-latency`), approved Change
Proposals during Final Check, and passed 16/22 with all three facts and all
three question checks. Its 1902s is 860s faster than the 2026-12-14 run.

All other case budgets were raised with the same rule: 1200 seconds per
Feature plus 1200, from 4800s for three Features to 7200s for five.

## Failures found during the rounds

Each failure below was traced and covered by a regression test. None was a
skill change.

- A question mentioning "change proposal" was treated as a Change Proposal
  gate and blocked on a missing Final Check report, deadlocking the run.
- A cold-start welcome screen swallowed the submitted prompt Enter.
- A clipped approval panel lost its footer and options off screen.
- The leading `@task-definition` was typed as plain text, so the TUI never
  attached the skill from its mention popup. Some runs only worked because
  the model looked up `.opencode/skills/task-definition/SKILL.md` by itself;
  others answered without the workflow. The runner now accepts the mention
  from the popup before typing the rest of the prompt.
- `stalled` never fired while the spinner glyph animated on an otherwise
  unchanged screen.
- The first rewrite dropped the skill's prose approval prompt, which one
  model run used instead of a question panel.
- A submit-confirmation loop shadowed the main run `deadline`, ending a run
  at 9s as `budget`.

The fixes live in commits `f2de89b` through `6a3e549` on the benchmark branch.

## Remaining gaps

- `issue` and most `stage-issue` checks still fail on seeded cases because
  the answer keys keep detector phrases from the old report format and do
  not match wording the v3 flow produces. Treat those dimensions as report
  only until the answer keys are rewritten and a sample of findings is
  checked by hand.
- `F-quiet-hours` fails on `oncall-notify` because the seeded fact was never
  asked. The answer-key seeds are absent from the prompt by design, so this is
  a skill miss (the run asked about escalation and acknowledgement but not
  quiet hours), not a case defect.
- Model behaviour varied across attempts: one `ingest-retry` run wrote a
  plan with 0 confirmed decisions and 2 open questions yet Final Check
  reported `PASS`, and one run answered in prose without creating any
  planning artifact. Both were stopped or recorded by the harness. These
  are skill/model observations, not harness defects.
- These two runs are the first complete v3 seeded results, not a baseline.
  A multi-run batch is needed before comparing rate changes.
