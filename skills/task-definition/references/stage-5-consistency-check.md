# Stage 5 — Consistency Check

**Goal:** Does it close? Verify the whole chain across all four artifact sets with independent reviewers, then produce a report the user approves.

This stage does not decompose further, and it does not fix anything. It reads everything and reports.

## Input

- `requirement-brief.md`
- `code-plan.md`
- `specs/**`
- `tickets/**`

Never give the reviewers the conversation history or another reviewer's findings. They judge the artifacts as a stranger would.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket, and compare them with the Code Plan. A missing artifact is a blocking finding, not a reason to skip the check. If no artifacts exist, the result is "cannot review", never PASS.

### 1. Choose the independence mode

- `subagents`: the host can run independent contexts.
- `sequential`: run the reviewers one after another, each re-reading the artifacts from scratch.
- `degraded`: only one context is available. Mark the review degraded; it may not claim independence.

Record the mode. It goes in the report.

### 2. Run the reviewers

Spawn or sequence three passes, each reading only the artifacts and its own reference:

- `references/reviewer-coverage.md`
- `references/reviewer-contradiction.md`
- `references/reviewer-scope.md`

Each returns findings and a filled checklist. An empty checklist means the pass did not finish.

### 3. Synthesize

Follow `references/reviewer-synthesizer.md`:

- merge findings by location and claim, not by wording,
- assign stable `C-NNN` ids,
- assign severity from the table,
- assign a challenger to every blocking candidate,
- write the report.

### 4. Challenge

Send each blocking candidate to a reviewer that did not raise it. That reviewer reads the artifact and the finding only, then answers:

- `confirm`: the evidence holds.
- `refute`: the evidence does not hold; say why.
- `dispute`: cannot decide without the user or more information.

A refuted finding leaves the findings list and appears in the report's Refuted table. A disputed finding becomes advisory.

### 5. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`.

Show it to the user. Record approval per `references/approval-record.md`.

### 6. Exit

Development Ready requires:

1. No confirmed blocking finding.
2. Every advisory has a recorded decision.
3. The report is approved.

## Rules

- Structural findings block: a missing artifact, a broken link, a cycle, a Ticket outside its Spec, an uncovered requirement or acceptance criterion.
- Judgement findings are advisory: vague wording, an undecided edge, a missing non-functional detail.
- Severity comes from the rule table, not from a reviewer's tone or confidence.
- A reviewer that times out, returns no checklist, or returns only "no problems found" means the review is incomplete, never passed.
- The challenge round covers blocking candidates only. Advisory findings are not challenged, to keep the cost bounded.
- Do not edit any artifact during this stage.

## Output

`reports/consistency-report.md` from `assets/consistency-report.md`.
