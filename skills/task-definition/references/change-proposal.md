# Change Proposal

An approved artifact is never edited silently. A change needs a proposal and an explicit user decision.

## Triggers

A new business requirement, a missed requirement, an infeasible plan, a moved Feature boundary, a wrong or incomplete acceptance criterion, a changed dependency, or a confirmed blocking consistency finding.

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

- <artifact>: <why>

## Stages to rerun

1. <stage>
2. <stage>
```

3. Show it to the user. Wait for an explicit decision.
4. On approval:
   - edit only the affected artifacts; their hash change invalidates their approvals,
   - rerun the affected stages in order and ask for approval again,
   - rerun the Consistency Check.
5. Record the outcome in `metadata/workflow.yaml`.

If the user declines, record the proposal and the refusal. Continue with the original plan.

## What reruns

| Change | Rerun |
|---|---|
| A confirmed requirement changes | Requirement, Code Plan, affected Specs, their Tickets, Consistency Check |
| A Feature boundary moves | Code Plan, every affected Spec, their Tickets, Consistency Check |
| One Spec's behavior changes | That Spec, its Tickets, Consistency Check |
| One Ticket's scope changes | That Ticket, Consistency Check |
| A dependency edge changes | Code Plan or Ticket graph, Consistency Check |

Unaffected artifacts keep their approvals. Do not rerun the whole workflow for a local change.

## Rules

- List the affected artifacts. Never estimate the set loosely.
- If you cannot tell whether an artifact is affected, treat it as affected.
- A Change Proposal is not a license to skip the consistency review.
- An advisory consistency finding does not open a Change Proposal. Record the decision and leave the artifact alone.
- After a consistency-driven Change Proposal, re-check only the artifacts it changed.
- Record the reason, not just the diff.
