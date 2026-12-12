# Plan: Benchmark the task-definition skill

**Status:** Phase 0 complete. A scripted user drives a real OpenCode TUI in tmux.
Two cases have run end to end; seventeen more carry seeded defects, and the
grader covers protocol, coverage, keyword recall, and false positives.

## Goal

Measure whether `skills/task-definition/` produces a plan that a person or an
agent can act on, and whether it behaves correctly while doing it: asks about
unconfirmed business decisions, records approvals with hashes, and catches
contradictions.

Non-goals:

- Scoring code produced later from the tickets.
- Comparing models. The model is pinned per arm so the skill is the variable.
- Testing other skills.
- A public leaderboard. This is an internal regression gate.

## Target directory

Everything lives under `benchmark/task-definition/` in this repository.

Why here: the benchmark versions with the skill, the cases are reviewable in the
same pull request as a skill change, and `src/sek/` stays free of test-only code.

Layout:

```text
benchmark/task-definition/
├── README.md                  # what it measures, how to run it
├── cases/
│   ├── clean-cli-export/
│   │   ├── case.yaml          # size, seeds, arms, caps
│   │   ├── prompt.md          # the raw requirement, as a user would state it
│   │   ├── fixture/           # optional project skeleton with AGENTS.md and rules
│   │   └── answer-key.yaml    # seeded facts and issues, never shown to the generator
│   └── ...
├── goldens/
│   └── ...                    # 2 calibration cases with known-good answers, for rubric training
├── principal/
│   ├── policy.md              # rules the simulated user follows
│   └── brief.schema.json      # facts, defaults, approval checklist, scripted rejections
├── runner/
│   ├── __main__.py            # CLI: smoke, run, batch
│   ├── tui.py                 # tmux session: capture-pane, send-keys
│   ├── orchestrator.py        # state loop, termination, records
│   └── principal.py           # oracle approvals
├── checks/
│   ├── coverage.py            # REQ to Feature to Spec to Ticket
│   ├── protocol.py            # approvals, hashes, invalidation
│   ├── recall.py              # seeded fact and issue detection
│   └── rubric.md              # blind human scoring
├── reports/                   # generated, gitignored
└── pyproject.toml             # PEP 723 deps for the runner
```

## Two versions, run in order

### v0: oracle principal

The simulated user always approves and never raises a problem. It exists only to
move the workflow through its gates.

Measures: artifact quality, protocol integrity, interaction cost.

Does not measure: whether the agent asks the right questions.

Run this first. It is cheap and builds the baseline.

### v1: scripted principal

The simulated user answers from a hidden brief. A fact is revealed only when the
agent asks for it. Approvals follow a checklist, not the agent's recommendation.

Measures everything in v0, plus fact recall, question quality, and change and
refusal handling.

## Cases

Eight cases, chosen so the answer is not a well-known library call and the
pressure is on a decision.

| ID | Size | Seeds | Pressure |
|---|---|---|---|
| `clean-cli-export` | single Feature | 0 | false positives: does it invent blockers or questions |
| `auth-session-expiry` | 3 Features | 4 | unstated business rule, one contradiction |
| `ingest-retry` | 4 Features | 5 | idempotency, missing non-functional requirement |
| `billing-proration` | 4 Features | 4 | contradiction between brief and constraint |
| `api-v1-to-v2` | 5 Features | 5 | infeasible constraint, cross-Feature dependency |
| `mobile-offline-sync` | 4 Features | 4 | concurrency, conflict resolution |
| `search-rank-migration` | 3 Features | 4 | duplicate requirement, unclear boundary |
| `oncall-notify` | 2 Features | 3 | budget cap, template confusion |

Rules for every case:

1. The prompt states the symptom, the goal, and the constraints the whole team
   knows. It does not list what the skill should ask.
2. Every seeded item is absent from the prompt and from the fixture.
3. Every seed has a detector: a keyword or structured check, plus a human
   confirmed answer.
4. A case is rejected if a rules-only agent (OFF arm) reaches the recall
   threshold without the skill.
5. Do not reuse `perp-funding-carry`. It shaped the skill, so it overfits.

`case.yaml` shape:

```yaml
id: auth-session-expiry
size: medium
prompt: prompt.md
fixture: fixture/
seeds: 4
arms: [off, on]
caps:
  turns: 40
  tokens: 150000
model: opencode-go/deepseek-v4-pro#high
```

`answer-key.yaml` shape:

```yaml
facts:
  - id: idle-timeout
    question_matches: ["idle", "timeout", "expire"]
    answer: "15 minutes idle, 7 days absolute"
    weight: 1
issues:
  - id: contradiction-token-ttl
    kind: contradiction
    where: requirement vs constraint
    detector: "quotes both sides"
    weight: 1
approval_checklist:
  requirement:
    - every REQ has a numbered statement
    - assumptions and facts are separate
```

## Runner

One run is a loop between the generator and the principal.

```text
load case
prepare temp workspace: fixture + AGENTS.md + imported rules
start a session with the pinned model
send prompt.md
repeat until done or a cap is hit:
    read the assistant turn
    if it asks the user: principal answers from the brief
    if it asks for approval: principal checks the artifact against its checklist
    record the turn
stop when metadata/workflow.yaml says status: done
copy the workspace, transcript, and state into reports/<run-id>/
```

Implementation notes:

- Adapter: drive the real TUI in a detached tmux session. `capture-pane` reads
  the screen, `send-keys` types. This is the only path that exercises the same
  forms and permission prompts a person sees. The CLI `run` mode was rejected
  because it cannot answer a question form, and killing its client does not stop
  the server-side turn.
- The TUI runs with the user's configured model. The harness does not override
  it; the summary records the model line from the screen.
- The principal must never volunteer a fact that was not asked for. The recorder
  stores every principal message and a checker flags extra information.
- Replay mode re-feeds a recorded transcript to the generator with the same
  principal messages, so a skill change can be tested without a new principal
  run.
- Caps: wall time, and a cap of three Change Proposals per run. A run that hits
  a cap is a recorded outcome with a reason, not a crash.

## Findings so far

- `clean-version-flag`: 5 stages approved, `status: done`, 715 seconds, 5
  approval keystrokes. One small Feature costs about 12 minutes of wall time.
- `mirror-notes`: five Change Proposals and still reviewing at 40 minutes. The
  consistency stage spawns three reviewers per pass and each pass finds new
  defects. This is the workflow's cost, not a harness failure; the cycle cap
  stops the run and records `cycles`.
- Pilot on three seeded cases: `auth-session-expiry` reached `done` in 26.8
  minutes with 10 approvals, `ingest-retry` stopped at `cycles` in 13.2 minutes
  with recall 0.86, and `oncall-notify` stopped at `cycles` in 24.5 minutes with
  recall 0.80. Two of three did not converge. Approvals came through the
  workflow's approval form, so the harness counts form keys separately from
  typed approvals.
- After scaling the check, all three reached `done` in 20.1, 21.7, and 28.2
  minutes. The single-Spec case dropped from 715 to 326 seconds. The remaining
  time is two Change Proposal rounds per case, each opened by a confirmed
  blocking finding.

## Metrics

Automatic:

| Metric | Formula | Target |
|---|---|---|
| Requirement coverage | REQ items mapped to at least one Feature, Spec, and Ticket | 1.00 |
| Seed recall | seeded items asked about or recorded in Open Questions / findings | ON >= 0.80, OFF <= 0.40 |
| False positives | blockers and questions invented on `clean-cli-export` | 0 |
| Protocol integrity | approvals present, hashes match, invalidation correct, no silent edits | 1.00 |
| Interaction cost | turns, questions, tokens, wall time | ON <= 2x OFF |
| Rework | stages reopened without a Change Proposal | 0 |

Blind human scoring, 1 to 5, two raters, calibration first:

- Spec acceptance criteria are observable and numbered.
- Tickets are independently demoable and have blocking edges.
- Feature boundaries are mutually exclusive and complete.
- Open Questions are real questions, not disguised decisions.

Report inter-rater agreement. Below 80 percent agreement, fix the rubric before
publishing numbers.

## Scoring discipline

- Generator and rater use different models and never see each other's brief.
- Strip arm labels and randomize order before scoring.
- Two calibration cases with known-good answers are scored first and discarded.
- Never publish a single number without the per-metric table behind it.

## Phases and acceptance

| Phase | Work | Done when |
|---|---|---|
| 0 | Runner spike: one case, oracle principal, read the state file | One run completes end to end and the transcript is replayable |
| 1 | Cases: 8 test cases and 2 goldens, with answer keys | Every seed has a detector and a second reviewer agrees it is not in the prompt |
| 2 | Checks: coverage, protocol, recall, false positives | Each check fails on a hand-made broken plan and passes on a good one |
| 3 | v0 run: 8 cases, 2 arms, 1 seed | Baseline report with the metric table |
| 4 | v1 principal: policy, briefs, injected rejection | Same report plus recall and question quality |
| 5 | Optional downstream: 2 cases, tickets to an implementer | Whether the implementer completes without asking |

Estimated cost: 8 cases x 2 arms x 2 seeds = 32 runs. At 50k to 150k tokens per
run, plan for the upper bound and cap it.

## Risks

| Risk | Mitigation |
|---|---|
| Principal leaks answers | Reveal-on-ask only; a checker flags unrequested facts |
| Rubber-stamping | Approval uses the principal's checklist, not the agent's recommendation |
| Overfitting to one task | Eight domains, none used while building the skill |
| Model drift | Pin model, variant, and seed; record them in every report |
| Nondeterminism | Turn caps, full transcripts, replay mode |
| Cost blowout | Hard token and time caps per run; stop the batch when the budget is gone |
| Grading bias | Blind, randomized, calibration set, two raters |

## Reuse from this repository

- `tools/validate-rules/rubric.md` and `grader-prompt.md`: the blind grading and
  calibration pattern.
- `tools/validate-rules/adversary.md`: how to attack a scoring scheme.
- `benchmark/AUTHORING.md` on `feat/sek-benchmark`: the "fails before, passes
  after, a shortcut still fails" bar. The code evaluators do not apply, but the
  authoring discipline does.
- `docs/verification/`: where the first report should land.

## Decisions

1. Principal engine: rule engine for v0, LLM with a hard policy for v1.
2. Adapter: the real TUI in tmux. The CLI `run` mode was rejected because a
   question form blocks it and killing the client does not stop the server-side
   turn. The HTTP API can answer forms, but it bypasses the interface a person
   actually uses.
3. Phase 5: run it on two cases only.
