# Consistency Check

**Goal:** Does it close? Verify the whole chain across all four artifact sets, then produce a report the user approves.

This stage does not decompose and does not fix anything. It reads, checks, and reports.

## Input

- `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.

Never give reviewers the conversation history or another reviewer's findings. They judge the artifacts as a stranger would.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket, and compare them with the Code Plan. A missing artifact is a blocking finding, not a reason to skip the check. If no artifacts exist, the result is `CANNOT REVIEW`, never PASS.

### 1. Precheck: freshness and scale

Answer two questions before a reviewer runs.

**Freshness.** If every stage approval is still valid and `reports/consistency-report.md` already covers the current artifact hashes, reuse that report. Do not review again.

**Scale.** Count the Specs and Tickets.

| Plan | Review |
|---|---|
| at most 1 Spec and at most 3 Tickets | one reviewer applies all three angles |
| anything larger | the three reviewers below, in parallel when the host allows subagents |

Record the scale and the independence mode in the report.

Independence modes:

- `subagents`: the host can run independent contexts.
- `sequential`: run the reviewers one after another, each re-reading the artifacts from scratch.
- `degraded`: only one context is available. Mark the review `degraded`. It may not claim independence.

### 2. Run the reviewers

A large plan runs three passes: coverage, contradiction, and scope. Each reads only its own artifact slice and its own section of `references/reviewers.md`. A subagent receives only its section.

A small plan runs one pass that applies all three angles.

Each pass returns findings and a filled checklist. An empty checklist means the pass did not finish.

### 3. Synthesize

Follow `references/synthesizer.md`:

- merge findings by location and claim, not by wording,
- assign stable `C-NNN` ids,
- assign severity from the table,
- select the blocking candidates for validation.

### 4. Validate findings

Send each blocking candidate to a reviewer that did not raise it. That reviewer reads the artifact and the finding only, then answers `confirm`, `refute`, or `dispute`.

- A refuted finding leaves the findings list and goes to the report's Refuted table.
- A disputed finding becomes advisory.
- Advisory findings are not validated and never trigger rework.
- A small plan may validate with the same reviewer that ran the single pass, since no second angle exists.

### 5. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`. Show it to the user and record the approval per `references/approval-record.md`.

### 6. Exit

Development Ready requires all three:

1. No confirmed blocking finding.
2. Every advisory has a recorded decision.
3. The report is approved.

When all three hold, close the workspace:

1. Re-read the stages. If any stage is still `pending`, the workspace is not done; stop and say which stage is open.
2. Set `status: done` in `metadata/workflow.yaml`. Until the check passes, the flag is a candidate, not a claim.
3. From the skill directory, run `python3 scripts/check_state.py <workspace>`. It checks that every stage is approved, every approval id resolves, and every hash matches.
4. If it fails, fix the state or the hash and run it again, leaving `status: done` in place. Do not revert first: the check rejects any other status and fails the same way. Revert to `in-progress` only if you stop without fixing it, and then do not report the workspace as done.
5. Show the workspace path, the artifact counts, and the report path.
6. Name implementation as the next step, then stop. Do not start it.

When a condition fails, say which one and what would close it. The workflow is not done.

## Rules

- Structural findings block: a missing artifact, a broken link, a cycle, a Ticket outside its Spec, an uncovered requirement or acceptance criterion.
- Judgment findings are advisory: vague wording, an undecided edge, a missing non-functional detail.
- Severity comes from the table, not from a reviewer's tone or confidence.
- A reviewer that times out, returns no checklist, or returns only "no problems found" means the review is incomplete, never passed.
- Only a confirmed blocking finding may open a Change Proposal. An advisory is recorded with a decision and left alone.
- After a Change Proposal, re-run the checks that cover the changed artifacts only. Do not repeat the full review.
- A plan with one Spec does not need three reviewers.
- The step scripts already check local validity. This stage checks what spans artifacts: contradictions across Specs, chain coverage, orphan artifacts, and cycles.
- Do not edit any artifact in this stage.

## Output

`reports/consistency-report.md` from `assets/consistency-report.md`.
