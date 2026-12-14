# Approval Record

Approval happens in the conversation. The user does not run a command.

Approval and verification are separate. A verification is a fresh-context gate with its own record under `metadata/verification/`. An approval is the user's confirmation of a stage artifact, recorded with a hash. A failed verification blocks approval.

## Gates

There are three approval gates:

| Gate | Recorded at | Covers |
|---|---|---|
| Requirement | Requirement | `requirement-brief.md` |
| Plan | Tickets | `code-plan.md`, every Spec, every ticket |
| Report | Final Check | `reports/consistency-report.md` |

Code Plan and Specs are verify-only. Their stage status is `verified`, they have no approval id, and the Plan approval covers their artifacts.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the stage states and the approvals. Start with every stage `pending`:

```yaml
workflow: task-definition@3
status: in-progress
publish: local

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

A workspace with all three approvals looks like this:

```yaml
workflow: task-definition@3
status: in-progress
publish: local

stages:
  requirement:
    status: approved
    approval_id: A001
  code-plan:
    status: verified
  specs:
    status: verified
  tickets:
    status: approved
    approval_id: A002
  final-check:
    status: approved
    approval_id: A003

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
    stage: tickets
    status: approved
    artifacts:
      - artifact: code-plan.md
        sha256: 77c0aa...
      - artifact: specs/F001-phone-login.md
        sha256: 5d1e44...
      - artifact: tickets/T001-phone-login.md
        sha256: 9a3f21...
    approved_at: 2026-12-14T09:20:00+08:00
    said: "The plan is right."

  - id: A003
    stage: final-check
    status: approved
    artifacts:
      - artifact: reports/consistency-report.md
        sha256: 08a5d9...
    approved_at: 2026-12-14T09:42:00+08:00
    said: "The report is fine."
```

- Stage summaries do not list `artifacts`. `check_state.py` derives the inventory from the workspace.
- The Plan approval is recorded on the Tickets stage. Its entry's `stage` is `tickets`; its artifacts include the Code Plan, every Spec, and every ticket.
- Every artifact has exactly one active approval entry. `check_state.py` compares the union of the entries with the workspace inventory.
- An `invalidated` entry is history. Keep it and `invalidated_by`; do not reference it.

## Recording

Use the script:

```sh
python3 scripts/record_approval.py <workspace> --stage requirement --id A001 --said "The requirement is right."
python3 scripts/record_approval.py <workspace> --stage tickets --id A002 --said "The plan is right."
python3 scripts/record_approval.py <workspace> --stage final-check --id A003 --said "The report is fine."
```

The script refuses to record a gate before its verification records pass, refuses a later gate before the earlier gate is approved, and refuses to edit a `done` workspace. It computes the hashes, writes the entry, removes any old stage `artifacts` list, and updates the stage summary.

If you record by hand:

1. Confirm the gate's verification records pass: run `check_verify.py --stage <covered-stage>` for every stage the gate covers.
2. Compute each artifact's digest: `shasum -a 256 <artifact>` (`sha256sum` on Linux).
3. Append an entry with the next free `A-NNN` id, the stage id, `status: approved`, the covered artifacts with digests, the time, and the user's exact words.
4. Set the stage summary to `status: approved` and point it at the new entry. Keep the old entry as history.
5. Read the file back and confirm the id resolves, names the same stage, and covers exactly the gate's artifacts.
6. Quote the user's words exactly, with their original strength.

Use this prompt shape:

```text
Approval: <Requirement | Plan | Report>
Artifacts:
- <path> (<sha256>)
Verification: pass (<counts; L3 notes>)
<show the artifact or point to it>
Say yes to approve, or tell me what to change.
```

One user confirmation produces one entry. Record an approval only after the verification passes.

## Checking

Before the next stage starts:

1. Every approval gate has an `approval_id`; its entry is `approved` and names that stage.
2. Code Plan and Specs are `verified` and have no approval id.
3. Each entry's artifact set equals the gate's artifacts:
   - Requirement: the brief.
   - Plan: the Code Plan, every Spec, every ticket.
   - Report: the report.
4. Every workspace artifact is covered by exactly one active entry.
5. Recompute each hash and compare it with the entry.

If a check fails, return the affected stage and every downstream stage to `pending`, tell the user which artifact changed, and mark the entry `invalidated` with `invalidated_by` naming the change or the Change Proposal.

## Invalidation

A changed artifact invalidates the earliest affected approval gate and every downstream gate. `references/change-proposal.md` owns the invalidation and rerun table. Follow it, then:

1. Set each affected entry to `status: invalidated` and add `invalidated_by`.
2. Remove its id from the stage summary and set the stage to `pending`.
3. Rerun the affected stages in order, with a new fresh-context verification and a new approval for each gate.

Keep every entry as history.

## Completion

A workspace is done when the three gates are approved, every verification is fresh, the report result is `PASS`, and the report is approved.

1. Set the top-level `status: done`. The flag is a candidate until the check passes.
2. From the skill directory, run `python3 scripts/check_state.py <workspace>`.
3. If it fails, fix the state or the artifact and run it again, leaving `status: done` in place. Reverting first makes the check fail on the status alone. Revert to `in-progress` only if you stop without fixing it.
4. Report the workspace as done only after the check passes.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove the user wrote the confirmation, because the agent records both. If a team needs that stronger guarantee, approve with a commit authored by the user.
