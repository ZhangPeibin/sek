# Approval Record

The user answers in chat; the agent runs `scripts/record_approval.py` and records the entry.

Verification and approval are separate. A verification is a fresh-context gate with its own record under `metadata/verification/`. An approval is the user's confirmation of a stage artifact, recorded with a hash. A failed verification blocks approval.

## Gates

Three approval gates:

| Gate | Recorded at | Covers |
|---|---|---|
| Requirement | Requirement | `requirement-brief.md` |
| Plan | Tickets | `code-plan.md`, every Spec, every ticket |
| Report | Final Check | `reports/consistency-report.md` |

Code Plan and Specs are verify-only: their status is `verified`, they have no approval id, and the Plan approval covers their artifacts.

## State file

`.sek/planning/<slug>/metadata/workflow.yaml` holds the stage states and approvals. Start with every stage `pending`:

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

With approvals recorded, one complete entry looks like this:

```yaml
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
```

- Stage summaries do not list `artifacts`; `check_state.py` derives the inventory from the workspace.
- The Plan approval sits on the Tickets stage (`stage: tickets`, `A002`) and covers the Code Plan, every Spec, and every ticket. The Report approval sits on the Final Check stage (`stage: final-check`, `A003`) and covers the report.
- Every artifact has exactly one active approval entry; `check_state.py` compares their union with the workspace inventory.
- Keep `invalidated` entries as history with `invalidated_by`; do not reference them.

## Recording

Use the script:

```sh
python3 scripts/record_approval.py <workspace> --stage requirement --id A001 --said "The requirement is right."
python3 scripts/record_approval.py <workspace> --stage tickets --id A002 --said "The plan is right."
python3 scripts/record_approval.py <workspace> --stage final-check --id A003 --said "The report is fine."
```

It refuses to record a gate before its verification passes or a later gate before the earlier gate is approved, and refuses a `done` workspace. It computes the hashes, writes the entry, removes old stage `artifacts`, and updates the stage summary.

Show the user this prompt shape. Summarize what is being approved in plain
language; never paste file hashes or the word `artifacts` into the chat. The
script writes hashes into the state file.

```text
Approval: <Requirement | Plan | Report>
What you are approving:
- <3 to 5 plain bullets: the outcome, scope, and any open questions>
Changed since last approval:       (only when an approved artifact changed)
- <what changed in plain words and why>
Files: <plain file names or links>
Verification: pass (<counts; L3 notes>)
Say yes to approve, or tell me what to change.
```

- Requirement: name the problem, the confirmed business rules, and any open questions.
- Plan: give each Feature in one line, the Spec and Ticket counts, and any open questions carried into the plan.
- Report: give the result, every blocking finding, and the advisory count.
- After a Change Proposal or revision, fill `Changed since last approval` with the proposal id and one bullet per changed item, and say which previous approval it replaces.
- A path or link is supplementary. Never answer an approval with only a file path, a hash list, or "see the file".
- Keep the prompt short enough to read in the chat without opening another file.

Record only after verification passes; one confirmation produces one entry. Quote the user's words exactly, with their original strength.

## Checking

Before the next stage starts:

1. Every approval gate has an `approval_id` whose entry is `approved` and names that stage; Code Plan and Specs are `verified` with no approval id.
2. Each entry covers exactly its gate's artifacts: Requirement the brief; Plan the Code Plan, every Spec, and every ticket; Report the report. Every workspace artifact is covered by exactly one active entry.
3. Recompute each hash and compare it with the entry.

If a check fails, return the affected stage and every downstream stage to `pending`, tell the user which artifact changed, and mark the entry `invalidated` with `invalidated_by` naming the change or the Change Proposal.

## Invalidation

A changed artifact invalidates the earliest affected approval gate and every downstream gate; `references/change-proposal.md` owns the rerun order. For each affected entry, set `status: invalidated` and add `invalidated_by`, remove its id from the stage summary, and set the stage to `pending`. Keep every entry as history.

## Completion

A workspace is done when the three gates are approved, every verification is fresh, the report result is `PASS`, and the report is approved.

1. Set `status: done`; it is a candidate until the check passes.
2. Run `python3 scripts/check_state.py <workspace>`.
3. If it fails, fix the state or artifact and run it again, leaving `status: done` in place. Revert to `in-progress` only if you stop without fixing it.
4. Report the workspace as done only after the check passes.

## Limit

This proves which versions were approved and that they have not changed since. It does not prove the user wrote the confirmation, because the agent records both. If a team needs that stronger guarantee, approve with a commit authored by the user.
