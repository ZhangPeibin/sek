# Consistency Check

**Goal:** Does it close? Verify the whole chain across all four artifact sets with independent reviewers, then produce a report the user approves.

This stage does not decompose and does not fix anything. It reads, checks, and reports.

## Input

- `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.

Never give reviewers the conversation history or another reviewer's findings. They judge the artifacts as a stranger would.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket, and compare them with the Code Plan. A missing artifact is a blocking finding, not a reason to skip the check. If no artifacts exist, the result is `CANNOT REVIEW`, never PASS.

### 1. Choose the independence mode

- `subagents`: the host can run independent contexts.
- `sequential`: run the reviewers one after another, each re-reading the artifacts from scratch.
- `degraded`: only one context is available. Mark the review `degraded`. It may not claim independence.

Record the mode in the report.

### 2. Run the reviewers

Run three passes: coverage, contradiction, and scope. Each reads only the artifacts and its own section of `references/reviewers.md`. A subagent receives only its section.

Each pass returns findings and a filled checklist. An empty checklist means the pass did not finish.

### 3. Synthesize

Follow `references/synthesizer.md`:

- merge findings by location and claim, not by wording,
- assign stable `C-NNN` ids,
- assign severity from the table,
- assign a challenger to every blocking candidate,
- write the report.

### 4. Challenge

Send each blocking candidate to a reviewer that did not raise it. That reviewer reads the artifact and the finding only, then answers `confirm`, `refute`, or `dispute`.

- A refuted finding leaves the findings list and goes to the report's Refuted table.
- A disputed finding becomes advisory.
- Advisory findings are not challenged.

### 5. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`. Show it to the user and record the approval per `references/approval-record.md`.

### 6. Exit

Development Ready requires all three:

1. No confirmed blocking finding.
2. Every advisory has a recorded decision.
3. The report is approved.

When all three hold, close the workspace:

1. Set `status: done` in `metadata/workflow.yaml`.
2. Show the workspace path, the artifact counts, and the report path.
3. Name implementation as the next step, then stop. Do not start it.

When a condition fails, say which one and what would close it. The workflow is not done.

## Rules

- Structural findings block: a missing artifact, a broken link, a cycle, a Ticket outside its Spec, an uncovered requirement or acceptance criterion.
- Judgment findings are advisory: vague wording, an undecided edge, a missing non-functional detail.
- Severity comes from the table, not from a reviewer's tone or confidence.
- A reviewer that times out, returns no checklist, or returns only "no problems found" means the review is incomplete, never passed.
- Do not edit any artifact in this stage.

## Output

`reports/consistency-report.md` from `assets/consistency-report.md`.
