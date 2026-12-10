# Approval Record

Approval happens in the conversation. The user does not run a command.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the approvals. Each approval is an entry with an id. The stage summary points at the entries that currently authorize the stage.

```yaml
mode: strict

stages:
  requirement:
    status: approved
    artifacts: [requirement-brief.md]
    approval_id: A001
  spec-definition:
    status: approved
    artifacts: [specs/F001-phone-login.md, specs/F002-email-login.md]
    approval_ids: [A002, A003]

approvals:
  - id: A001
    stage: requirement
    status: approved
    artifacts:
      - artifact: requirement-brief.md
        sha256: 201b12...
    approved_at: 2026-12-10T09:05:00+08:00
    said: "需求没问题，可以继续。"

  - id: A002
    stage: spec-definition
    status: approved
    artifacts:
      - artifact: specs/F001-phone-login.md
        sha256: 08a5d9...
    approved_at: 2026-12-10T09:22:00+08:00
    said: "F001 可以。"

  - id: A004
    stage: code-planning
    status: invalidated
    invalidated_by: CP-001
    approved_at: 2026-12-10T09:12:00+08:00
    said: "Code Plan 可以。"
```

- Use `approval_id` when the stage has one approval, `approval_ids` when it has several.
- An entry with `status: invalidated` is history. It keeps `invalidated_by` and may omit `artifacts`.
- A merged Adaptive approval is one entry with several artifacts, for example `requirement-brief.md` and `code-plan.md`.

## Recording

1. Compute each artifact's digest:

```sh
shasum -a 256 <artifact>
```

Use `sha256sum` on Linux.

2. Append an entry with the next free `A-NNN` id, the stage, `status: approved`, the artifact list with digests, the time, and the user's exact words.
3. Point the stage summary at the entry. Replace the previous id for that stage; keep the previous entry as history.
4. Quote the user's words exactly. Do not paraphrase them into a stronger statement.

One user confirmation produces one entry, even when it covers several artifacts. Do not split one confirmation into several entries to look like separate gates.

## Checking

Before a later stage uses an approved artifact:

1. Resolve the stage's `approval_id` or `approval_ids`.
2. Every referenced entry must have `status: approved`.
3. Recompute each artifact's digest and compare it with the entry.
4. The entry must cover the stage's current artifact list.

If any check fails, the stage returns to pending. Tell the user which artifact changed, and mark the entry `status: invalidated` with `invalidated_by` naming the change or the Change Proposal.

## Invalidation

When an artifact changes after approval, or a Change Proposal lands:

1. Set the entry to `status: invalidated`.
2. Add `invalidated_by`.
3. Remove the id from the stage summary and set the stage `status: pending`.

Never delete an entry. The history is what shows which version was approved and why it stopped applying.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove that the user rather than the agent wrote the confirmation, because the agent records both.

Say this plainly if asked. A team that needs the stronger guarantee can approve with a commit authored by the user instead.
