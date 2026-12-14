# Final Check

**Goal:** Does the whole chain close, and does the plan match the recorded approvals? Verify across every artifact, then produce a report the user approves.

This stage reads, checks, and reports. It writes only the report.

## Input

- `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.
- `metadata/verification/**`.
- `metadata/workflow.yaml` and its approval entries.
- The three approval gate entries.

Give each reviewer only its artifact slice and its angle. The conversation and another reviewer's findings stay out of its input.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket, and compare them with the Code Plan and the stage artifact lists. A missing artifact is a blocking finding, not a reason to skip the check. If no artifacts exist, the result is `CANNOT REVIEW`, never PASS.

### 1. Freshness

From the skill directory, run:

```sh
python3 scripts/check_plan.py --stage all <workspace>
python3 scripts/check_verify.py <workspace>
```

Every stage verification must pass and every input hash must match. A stale record sends the work back to its stage. Review only artifacts whose verification is fresh.

### 2. Scale and independence

Count the Specs and Tickets.

| Plan | Review |
|---|---|
| at most 1 Spec and at most 3 Tickets | one fresh-context reviewer applies all three angles |
| anything larger | three fresh-context reviewers, in parallel when the host allows subagents |

Record the scale and the independence mode in the report. Every reviewer runs in a fresh context. Record only the independence the host actually provided.

### 3. Run the reviewers

Run the reviewers per `references/reviewers.md`: coverage, contradiction, and scope. A small plan uses one pass with all three angles. Each pass returns findings and a filled checklist; an empty checklist means the pass did not finish.

### 4. Synthesize

Follow `references/synthesizer.md` for merging, ids, severity, and the blocking candidates.

### 5. Validate blocking findings

Validate each blocking candidate per `references/synthesizer.md` with a reviewer that did not raise it. A refuted finding goes to the Refuted table; a disputed finding becomes advisory. A small plan may validate with the same reviewer that ran the single pass.

### 6. Handle L1 findings

Every confirmed blocking finding here is L1, because every producing stage is verified and the Plan gate is approved. Write a Change Proposal per `references/change-proposal.md`:

1. Name the owner stage and every affected artifact.
2. Invalidate the earliest affected approval gate and every downstream gate.
3. Set the owner and every downstream stage to `pending`.
4. Re-run the owner's work, script check, fresh-context verification, and gate approval, then the downstream stages in order.
5. Run Final Check again.

Change an approved artifact only through the Change Proposal.

### 7. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`. Show it to the user and record the approval per `references/approval-record.md`.

An advisory finding is L3. Record it under Advisory and Known Open. The report approval accepts it; the user is not asked to decide each advisory.

### 8. Exit

Development Ready requires all four:

1. No confirmed blocking finding.
2. Every stage verification passes with matching input hashes.
3. Every artifact is covered by exactly one current approval gate.
4. The report is approved.

When all four hold, close the workspace:

1. Re-read the stages. If any stage is not `approved`, the workspace is not done; stop and say which stage is open.
2. Set `status: done` in `metadata/workflow.yaml`. Until the check passes, the flag is a candidate, not a claim.
3. From the skill directory, run `python3 scripts/check_state.py <workspace>`.
4. If it fails, fix the state or the artifact and run it again, leaving `status: done` in place. If the fix changes an approved artifact, invalidate its approval and ask again before rerunning. Revert to `in-progress` only if you stop without fixing it. Report the workspace as done only after the check passes.
5. Show the workspace path, the artifact counts, and the report path.
6. Name implementation as the next step, then stop before starting it.

When a condition fails, say which one and what would close it. The workflow is not done.

## Rules

- A confirmed blocking finding is L1; an advisory finding is L3. Severity comes from `references/synthesizer.md`, not from a reviewer's tone or confidence.
- A reviewer that times out, returns no checklist, or returns only "no problems found" means the review is incomplete, never passed.
- Only a confirmed blocking finding may open a Change Proposal.
- After a Change Proposal, re-run the affected stages and their verifications. Re-run the angles that cover the changed artifacts after the owner is re-approved.
- The stage scripts check local validity. This stage checks what spans artifacts: contradictions across Specs, whole-chain coverage, orphan artifacts, cycles, and approval completeness.

## Output

- `reports/consistency-report.md` from `assets/consistency-report.md`.
