# Final Check

**Goal:** Does the whole chain close, and does the plan match the recorded approvals? Verify across every artifact, then produce a report the user approves.

This stage does not decompose. It reads, checks, and reports. It does not edit a plan artifact.

## Input

- `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.
- `metadata/verification/**`.
- `metadata/workflow.yaml` and its approval entries.
- The per-stage approvals.

Never give a reviewer the conversation history or another reviewer's findings. They judge the artifacts as a stranger would.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket, and compare them with the Code Plan and the stage artifact lists. A missing artifact is a blocking finding, not a reason to skip the check. If no artifacts exist, the result is `CANNOT REVIEW`, never PASS.

### 1. Freshness

From the skill directory, run:

```sh
python3 scripts/check_plan.py --stage all <workspace>
python3 scripts/check_verify.py <workspace>
```

Every stage verification must pass and every input hash must match. A stale record sends the work back to its stage. Do not review an artifact whose verification is stale.

### 2. Scale and independence

Count the Specs and Tickets.

| Plan | Review |
|---|---|
| at most 1 Spec and at most 3 Tickets | one fresh-context reviewer applies all three angles |
| anything larger | three fresh-context reviewers, in parallel when the host allows subagents |

Record the scale and the independence mode in the report. Every reviewer runs in a fresh context. If the host cannot provide one, say so in the report and never claim independence.

### 3. Run the reviewers

A large plan runs three passes: coverage, contradiction, and scope. Each reads only its own artifact slice and its own section of `references/reviewers.md`. A subagent receives only its section.

A small plan runs one pass that applies all three angles.

Each pass returns findings and a filled checklist. An empty checklist means the pass did not finish.

### 4. Synthesize

Follow `references/synthesizer.md`:

- merge findings by location and claim, not by wording,
- assign stable `C-NNN` ids,
- assign severity from the table,
- select the blocking candidates for validation.

### 5. Validate blocking findings

Send each blocking candidate to a reviewer that did not raise it. That reviewer reads the artifact and the finding only, then answers `confirm`, `refute`, or `dispute`.

- A refuted finding leaves the findings list and goes to the report's Refuted table.
- A disputed finding becomes advisory.
- A small plan may validate with the same reviewer that ran the single pass, since no second angle exists.

### 6. Handle L1 findings

Every confirmed blocking finding at this point is L1, because every producing stage is approved. Write a Change Proposal per `references/change-proposal.md`:

1. Name the owning stage and every affected artifact.
2. Invalidate that stage's approval and every downstream approval.
3. Set the owner and every downstream stage to `pending`.
4. Re-run the owner's work, script, fresh-context verification, and approval, then the downstream stages in order.
5. Run Final Check again.

Do not edit an approved artifact without the Change Proposal.

### 7. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`. Show it to the user and record the approval per `references/approval-record.md`.

An advisory finding is L3. Record it under Advisory and Known Open. The report approval accepts it; do not ask the user to decide each advisory.

### 8. Exit

Development Ready requires all four:

1. No confirmed blocking finding.
2. Every stage verification passes with matching input hashes.
3. Every artifact is covered by exactly one current stage approval.
4. The report is approved.

When all four hold, close the workspace:

1. Re-read the stages. If any stage is not `approved`, the workspace is not done; stop and say which stage is open.
2. Set `status: done` in `metadata/workflow.yaml`. Until the check passes, the flag is a candidate, not a claim.
3. From the skill directory, run `python3 scripts/check_state.py <workspace>`.
4. If it fails, fix the state or the artifact and run it again, leaving `status: done` in place. If the fix changes an approved artifact, invalidate its approval and ask again before rerunning. Revert to `in-progress` only if you stop without fixing it, and then do not report the workspace as done.
5. Show the workspace path, the artifact counts, and the report path.
6. Name implementation as the next step, then stop. Do not start it.

When a condition fails, say which one and what would close it. The workflow is not done.

## Rules

- Structural findings block: a missing artifact, a broken link, a cycle, a Ticket outside its Spec, an uncovered requirement or acceptance criterion.
- Judgment findings are advisory: vague wording, an undecided edge, a missing non-functional detail.
- Severity comes from the table, not from a reviewer's tone or confidence.
- A reviewer that times out, returns no checklist, or returns only "no problems found" means the review is incomplete, never passed.
- Only a confirmed blocking finding may open a Change Proposal.
- After a Change Proposal, re-run the affected stages and their verifications. Do not repeat the full review before the owner is re-approved.
- A plan with one Spec does not need three reviewers, but it still needs a fresh context.
- The stage scripts already check local validity. This stage checks what spans artifacts: contradictions across Specs, whole-chain coverage, orphan artifacts, cycles, and approval completeness.
- Do not edit any plan artifact in this stage.

## Output

- `reports/consistency-report.md` from `assets/consistency-report.md`.
