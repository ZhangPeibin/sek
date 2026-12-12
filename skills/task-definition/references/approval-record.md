# Approval Record

Approval happens in the conversation. The user does not run a command.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the approvals. Each approval is an entry with an `id`. A stage summary points at the entries that authorize it. Use `approval_id` for one entry and `approval_ids` for several.

```yaml
mode: strict
status: in-progress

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
    said: "The requirement is fine, continue."

  - id: A002
    stage: spec-definition
    status: approved
    artifacts:
      - artifact: specs/F001-phone-login.md
        sha256: 08a5d9...
    approved_at: 2026-12-10T09:22:00+08:00
    said: "F001 is fine."

  - id: A004
    stage: code-planning
    status: invalidated
    invalidated_by: CP-001
    approved_at: 2026-12-10T09:12:00+08:00
    said: "The code plan is fine."
```

- An `invalidated` entry is history. Keep it, keep `invalidated_by`, and omit `artifacts` if needed.
- A merged Adaptive approval is one entry with several artifacts.

## Recording

1. Compute each artifact's digest: `shasum -a 256 <artifact>` (`sha256sum` on Linux).
2. Append an entry with the next free `A-NNN` id, the stage, `status: approved`, the artifacts with digests, the time, and the user's exact words.
3. Point the stage summary at the new entry. Keep the old entry as history.
4. Read the file back and confirm the id in the stage summary exists in the `approvals` list. A stage must never name an id that has no entry.
   In Strict mode, do not point two stages at one entry. Shared entries exist only for an Adaptive merge.
5. Quote the user's words exactly. Do not strengthen them.

One user confirmation produces one entry, even when it covers several artifacts.

## Checking

Before a later stage uses an approved artifact:

1. Resolve the stage's `approval_id` or `approval_ids`.
2. Each referenced entry must be `approved`.
3. Recompute each digest and compare it with the entry.
4. The entry must cover the stage's current artifact list.

If a check fails, return the stage to pending. Tell the user which artifact changed, and mark the entry `invalidated` with `invalidated_by` naming the change or the Change Proposal.

## Invalidation

1. Set the entry to `status: invalidated` and add `invalidated_by`.
2. Remove its id from the stage summary and set the stage to `pending`.

Never delete an entry.

## Completion

A workspace is done when the consistency report is approved and no blocking finding is open. Record it in the same state file:

1. From the skill directory, run `python3 scripts/check_state.py <workspace>`. It verifies every stage id, every hash, and strict-mode entry sharing. If it fails, fix the state; a missing id or a mismatch blocks completion.
2. Set the top-level `status: done`.
3. Keep every stage and approval entry as it stands. Completion is a separate flag, not another approval.
4. On resume, `status: done` means the workflow is finished. Report that and do not reopen a stage without a Change Proposal.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove the user wrote the confirmation, because the agent records both. If a team needs that stronger guarantee, approve with a commit authored by the user.
