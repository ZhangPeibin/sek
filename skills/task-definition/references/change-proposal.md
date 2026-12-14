# Change Proposal

An approved artifact is never edited silently. A change needs a proposal and an explicit user decision.

## Triggers

A new business requirement, a missed requirement, an infeasible plan, a moved Feature boundary, a wrong or incomplete acceptance criterion, a changed dependency, an L1 verification finding, or a confirmed blocking Final Check finding.

A finding before the owning stage is approved is not a Change Proposal when the fix stays inside that stage's unapproved artifact. Fix it, rerun the stage script, and re-verify. A finding that would edit an already approved artifact is always a Change Proposal, even when the edit looks mechanical.

## Process

1. Stop work on the affected artifacts. Do not edit them.
2. Draft the proposal at `metadata/change-proposals/CP-NNN.md`:

```markdown
# CP-001: <title>

## Reason

## Change

## Affected

- Requirement: REQ-001
- Features: F001
- Specs: specs/F001-<slug>.md
- Tickets: tickets/T001-<slug>.md, tickets/T002-<slug>.md

## Dependencies

- Changed edges: <none | list>

## Approvals invalidated

- <gate>: <why>

## Verification records to rerun

- <stage>: <why>

## Stages to rerun

1. <stage>
2. <stage>
```

3. Show it to the user. Wait for an explicit decision.
4. On approval:
   - edit only the affected artifacts,
   - set the top-level status to `in-progress`,
   - invalidate the earliest affected approval gate and every downstream gate,
   - set every affected stage to `pending`,
   - rerun the affected stages in order: work, `check_plan.py --stage`, a new fresh-context verification, `check_verify.py --stage`, then a new approval for each affected gate,
   - run Final Check again.
5. Record the outcome in `metadata/workflow.yaml` through the approval entries. The proposal file stays as history.

If the user declines, record the proposal and the refusal. Continue with the original plan.

## What reruns

| Change | Rerun in order |
|---|---|
| A confirmed requirement changes | Requirement, Code Plan, Specs, Tickets, Final Check |
| A Feature boundary moves | Code Plan, Specs, Tickets, Final Check |
| A Feature dependency changes | Code Plan, Specs, Tickets, Final Check |
| One Spec's behavior changes | Specs, Tickets, Final Check |
| One ticket's scope changes | Tickets, Final Check |
| A ticket dependency changes | Tickets, Final Check |
| The report changes | Final Check |

This table is the single source for invalidation and rerun; `references/approval-record.md` points here. The three gates are Requirement, Plan (recorded at Tickets), and Report. A brief change invalidates all three. A Code Plan, Spec, or ticket change invalidates Plan and Report. A report change invalidates Report. Each affected stage gets a new fresh-context verifier. Its verification record hashes the affected inputs, so the old record cannot be reused.

## Rules

- List every affected artifact exactly. If you cannot tell whether an artifact is affected, treat it as affected.
- Invalidate the whole downstream chain, so no active approval covers an artifact whose input changed.
- A Change Proposal still requires verification and Final Check.
- An L3 advisory does not open a Change Proposal. Record it in the verification record or the report.
- After a change, a stage passes only after a new fresh-context verification. An approval gate also needs a new approval.
- Record the reason, not just the diff.
