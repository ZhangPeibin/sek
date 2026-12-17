# Change Proposal

An approved artifact is never edited silently. A change needs a proposal and an explicit user decision.

## Triggers

A new business requirement, a missed requirement, an infeasible plan, a moved Feature boundary, a wrong or incomplete acceptance criterion, a changed dependency, an L1 verification finding, or a confirmed blocking Final Check finding.

A finding before the owning stage is approved stays inside that stage's unapproved artifact: fix it, rerun the stage script, and re-verify. Editing an already approved artifact is always a Change Proposal, even when the edit looks mechanical.

## Process

1. Stop work on the affected artifacts; do not edit them.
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

3. Show the proposal in the chat and wait for an explicit decision. Give the title, a short Reason, what changes, the affected files, and the approvals it invalidates in plain language. A path to the proposal file is supplementary, never the only thing shown.
4. On approval, edit only the affected artifacts, update `metadata/workflow.yaml` per `references/approval-record.md` Invalidation, and rerun the stages in the order below, ending with Final Check again.
5. Record the outcome through the approval entries; the proposal file stays as history.

If the user declines, record the proposal and refusal, then continue the original plan.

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

This table is the single source for rerun order; `references/approval-record.md` points here. Each affected stage gets a new fresh-context verifier and, at a gate, a new approval; old verification records hash the affected inputs and cannot be reused.

## Rules

- List every affected artifact exactly. If you cannot tell whether an artifact is affected, treat it as affected.
- Invalidate the whole downstream chain so no active approval covers an artifact whose input changed.
- A Change Proposal still requires verification and Final Check.
- An L3 advisory does not open a Change Proposal; record it in the verification record or the report.
- After a change, a stage passes only after a new fresh-context verification; an approval gate needs a new approval.
- Record the reason, not just the diff.
