# Approval Record

Approval happens in the conversation. The user does not run a command.

Approval and verification are separate. A verification is a fresh-context gate with its own record under `metadata/verification/`. An approval is the user's confirmation of a stage artifact, recorded with a hash. A failed verification blocks approval.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the approvals. Each approval is an entry with an `id`. A stage summary points at the entry that authorizes it.

There are five stages, so a finished workspace has five active entries. Start the file with every stage `pending`:

```yaml
workflow: task-definition@3
status: in-progress

stages:
  requirement:
    status: pending
  code-plan:
    status: pending
  specs:
    status: pending
  tickets:
    status: pending
  final-check:
    status: pending
```

A workspace with all five approvals looks like this:

```yaml
workflow: task-definition@3
status: in-progress

stages:
  requirement:
    status: approved
    artifacts:
      - requirement-brief.md
    approval_id: A001
  code-plan:
    status: approved
    artifacts:
      - code-plan.md
    approval_id: A002
  specs:
    status: approved
    artifacts:
      - specs/F001-phone-login.md
      - specs/F002-email-login.md
    approval_id: A003
  tickets:
    status: approved
    artifacts:
      - tickets/T001-phone-login.md
      - tickets/T002-email-login.md
    approval_id: A004
  final-check:
    status: approved
    artifacts:
      - reports/consistency-report.md
    approval_id: A005

approvals:
  - id: A001
    stage: requirement
    status: approved
    artifacts:
      - artifact: requirement-brief.md
        sha256: 201b12...
    approved_at: 2026-12-14T09:05:00+08:00
    said: "The requirement is right."

  - id: A002
    stage: code-plan
    status: approved
    artifacts:
      - artifact: code-plan.md
        sha256: 77c0aa...
    approved_at: 2026-12-14T09:20:00+08:00
    said: "The split is right."
```

- The example shows the first two entries. A003 to A005 follow the same shape for Specs, Tickets, and Final Check.
- Every stage has its own entry. One entry never covers two stages.
- An entry's artifact set must equal its stage's artifact set exactly.
- The stage summary is the source of truth for which entry is active.
- An `invalidated` entry is history. Keep it and `invalidated_by`; do not reference it.

## Recording

1. Confirm the stage verification has `verdict: pass` and `check_verify.py --stage <stage>` passes.
2. Compute each artifact's digest: `shasum -a 256 <artifact>` (`sha256sum` on Linux).
3. Append an entry with the next free `A-NNN` id, the stage id, `status: approved`, the artifacts with digests, the time, and the user's exact words.
4. Point the stage summary at the new entry. Keep the old entry as history.
5. Read the file back and confirm the id in the stage summary exists in the `approvals` list, names the same stage, and covers exactly the stage's artifacts.
6. Quote the user's words exactly. Do not strengthen them.

Use this prompt shape:

```text
Approval: <Stage>
Artifacts:
- <path> (<sha256>)
Verification: pass (<counts; L3 notes>)
<show the artifact or point to it>
Say yes to approve, or tell me what to change.
```

One user confirmation produces one entry. Never record an approval before the verification passes.

## Checking

Before the next stage starts:

1. Resolve the stage's `approval_id` or `approval_ids`.
2. Each referenced entry must be `approved` and must name that stage.
3. Recompute each digest and compare it with the entry.
4. The entry's artifact set must equal the stage's current artifact set.

If a check fails, return the stage and every downstream stage to `pending`, tell the user which artifact changed, and mark the entry `invalidated` with `invalidated_by` naming the change or the Change Proposal. Verification records for the affected stages become stale by hash and must be rerun.

## Invalidation

A changed artifact invalidates its own stage approval and every downstream approval:

| Change | Invalidates |
|---|---|
| `requirement-brief.md` | Requirement, Code Plan, Specs, Tickets, Final Check |
| `code-plan.md` | Code Plan, Specs, Tickets, Final Check |
| a Spec | Specs, Tickets, Final Check |
| a ticket | Tickets, Final Check |
| `reports/consistency-report.md` | Final Check |

1. Set each affected entry to `status: invalidated` and add `invalidated_by`.
2. Remove its id from the stage summary and set the stage to `pending`.
3. Rerun the affected stages in order, with a new fresh-context verification and a new approval for each.

Never delete an entry.

## Completion

A workspace is done when every stage is approved, every verification is fresh, the report result is `PASS`, and the report is approved.

1. Set the top-level `status: done`. The flag is a candidate until the check passes.
2. From the skill directory, run `python3 scripts/check_state.py <workspace>`.
3. If it fails, fix the state or the artifact and run it again, leaving `status: done` in place. Reverting first makes the check fail on the status alone. Revert to `in-progress` only if you stop without fixing it.
4. Do not report the workspace as done until the check passes.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove the user wrote the confirmation, because the agent records both. If a team needs that stronger guarantee, approve with a commit authored by the user.
