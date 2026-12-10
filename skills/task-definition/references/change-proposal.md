# Change Proposal

An approved artifact is never edited silently. A change needs a proposal and a user decision.

## Triggers

- A new business requirement appears.
- A requirement was missed.
- The plan is infeasible.
- A Feature boundary must move.
- An acceptance criterion is wrong or incomplete.
- A dependency changes.

## Process

1. Stop work on the affected artifacts. Do not edit them.
2. Draft the proposal:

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

- <artifact> — <why>

## Stages to rerun

1. <stage>
2. <stage>
```

3. Show it to the user. Wait for an explicit decision.
4. On approval:
   - edit only the affected artifacts,
   - let the hash change invalidate their approvals,
   - rerun the affected stages in order,
   - ask for approval again,
   - rerun the Consistency Check.
5. Record the proposal at `metadata/change-proposals/CP-NNN.md` and the outcome in `metadata/workflow.yaml`.

If the user declines, record the proposal and the refusal. Continue with the original plan.

## What reruns

| Change | Rerun |
|---|---|
| A confirmed requirement changes | Requirement, Code Plan, affected Specs, their Tickets, Consistency Check |
| A Feature boundary moves | Code Plan, every affected Spec, their Tickets, Consistency Check |
| One Spec's behaviour changes | That Spec, its Tickets, Consistency Check |
| One Ticket scope changes | That Ticket, Consistency Check |
| A dependency edge changes | Code Plan or Ticket graph, Consistency Check |

Unaffected artifacts keep their approvals. Do not rerun the whole workflow for a local change.

## Rules

- Never estimate the affected set loosely. List the artifacts.
- If an approval's artifact is untouched, its record stays valid.
- If you cannot tell whether an artifact is affected, treat it as affected.
- A Change Proposal is not a licence to skip the consistency review.
- Record the reason, not just the diff.
