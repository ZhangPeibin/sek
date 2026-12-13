# Approval Record

Approval happens in the conversation. The user does not run a command.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the approvals. Each approval is an entry with an `id`. A stage summary points at the entries that authorize it. Use `approval_id` for one entry and `approval_ids` for several.

There are two stages, so at most two entries are active: one for the plan, one for the review report.

```yaml
status: in-progress

stages:
  plan:
    status: approved
    artifacts:
      - requirement-brief.md
      - code-plan.md
      - specs/F001-phone-login.md
      - specs/F002-email-login.md
      - tickets/T001-phone-login.md
    approval_id: A001
  review:
    status: approved
    artifacts: [reports/consistency-report.md]
    approval_id: A002

approvals:
  - id: A001
    stage: plan
    status: approved
    artifacts:
      - artifact: requirement-brief.md
        sha256: 201b12...
      - artifact: code-plan.md
        sha256: 77c0aa...
    approved_at: 2026-12-10T09:05:00+08:00
    said: "The plan is fine, continue."

  - id: A002
    stage: review
    status: approved
    artifacts:
      - artifact: reports/consistency-report.md
        sha256: 08a5d9...
    approved_at: 2026-12-10T09:22:00+08:00
    said: "The report is fine."
```

- The plan approval is one entry covering every plan artifact. Do not split it per Spec or per ticket.
- An `invalidated` entry is history. Keep it, keep `invalidated_by`, and omit `artifacts` if needed.

## Recording

1. Compute each artifact's digest: `shasum -a 256 <artifact>` (`sha256sum` on Linux).
2. Append an entry with the next free `A-NNN` id, the stage, `status: approved`, the artifacts with digests, the time, and the user's exact words.
3. Point the stage summary at the new entry. Keep the old entry as history.
4. Read the file back and confirm the id in the stage summary exists in the `approvals` list. A stage must never name an id that has no entry, and the plan and review stages must not share one.
5. Quote the user's words exactly. Do not strengthen them.

One user confirmation produces one entry, even when it covers several artifacts.

## Checking

Before the review uses the approved plan:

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

1. Set the top-level `status: done`. The flag is a candidate until the check passes.
2. From the skill directory, run `python3 scripts/check_state.py <workspace>`. It verifies every stage id, every hash, and that the plan and review stages do not share an entry.
3. If it fails, fix the state or the hash and run it again, leaving `status: done` in place. Reverting first makes the check fail on the status alone. Revert to `in-progress` only if you stop without fixing it.
4. Keep every stage and approval entry as it stands. Completion is a separate flag, not another approval.
5. On resume, rerun `check_state.py`; `status: done` and a passing check mean the workflow is finished. Do not reopen a stage without a Change Proposal.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove the user wrote the confirmation, because the agent records both. If a team needs that stronger guarantee, approve with a commit authored by the user.
