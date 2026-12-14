# Plan: task-definition per-stage verification

The decisions are in `discussion.md`. This plan is the implementation contract.

## Goal

Replace the one-pass Plan stage with five stages, each with a script check and a fresh-context verify gate. Record approvals at Requirement, Plan (Tickets), and Report; Code Plan and Specs are verify-only. Make the final state check prove that every artifact has one current approval and one fresh verification.

## Changes

### Workflow

- `skills/task-definition/workflow.yaml` version 3: five stages, input slices, verification records, approval required at Requirement, Tickets, and Final Check.
- `skills/task-definition/SKILL.md`: the producing-stage loop, the verification and approval distinction, hard rules, and context pointers. Stage config, approval coverage, levels, and the Final Check process live in their own files.
- Remove `references/to-plan.md`. It describes the one-pass flow that this change replaces.

### Stage references

- `references/to-requirement.md`: save the source and author the brief; the shared loop runs the Requirement script, verify, and approval.
- `references/to-code-planning.md`: author the plan; the shared loop verifies it against the brief. The Plan approval comes at Tickets.
- `references/to-spec.md`: write every Spec; the shared loop verifies each against the Code Plan. The Plan approval covers the set.
- `references/to-ticket.md`: write every ticket; the shared loop verifies each Spec's ticket set against that Spec. The Plan approval is recorded here.
- `references/to-check.md`: Final Check with freshness, three reviewers, L1 handling, report approval, and `check_state.py`.
- `references/verify/`: new. `protocol.md` holds independence, levels, verdict, record format, and common rules. `requirement.md`, `code-plan.md`, `spec.md`, and `tickets.md` hold one stage's questions and counts.
- `references/approval-record.md`: three gate entries, derived artifact coverage, invalidation by downstream chain.
- `references/change-proposal.md`: pre-approval fixes versus post-approval changes, stage rerun table, verification reruns.
- `references/reviewers.md` and `references/synthesizer.md`: Final Check wording, L1/L3 mapping, no per-advisory user decision.

### Assets

- `assets/verification.md`: the record the verifier writes.
- `assets/consistency-report.md`: verification and approval counts, L3 advisory table.

### Scripts

- `scripts/planning_common.py`: shared parsing for brief, plan, Specs, tickets, verification records, and report.
- `scripts/check_plan.py`: `--stage requirement|code-plan|specs|tickets|all`.
  - Requirement: source and brief sections, REQ id, facts and placeholders.
  - Code Plan: Feature rows, rationale, DAG, order, constraints, requirement citation.
  - Specs: one Spec per Feature, AC ids and demonstrating surfaces, sections, hygiene.
  - Tickets: parent Feature and Spec, ticket ACs inside the parent Spec, coverage, edges, cycles, sections, type.
- `scripts/check_verify.py`: expected records, stage and Feature match, verdict, level consistency, exact input slice, current hashes.
- `scripts/record_approval.py`: writes an approval entry with artifact hashes, marks the stage approved, drops old stage artifact lists, and invalidates an entry.
- `scripts/check_state.py`: v3 state parser, three approval gates, two verify-only stages, derived artifact coverage, one approval per artifact, current hashes, fresh verifications, report `PASS`, open blocking findings. Legacy two-stage states without `workflow` keep the older checks; any other missing `workflow` key is an error.

### Tests

`tests/test_task_definition_checks.py` covers:

- a clean workspace passes every stage, every verification, and the final state;
- a missing brief section;
- a Feature DAG cycle;
- a Spec criterion without a demonstrating surface;
- a ticket that claims an unknown criterion;
- a ticket with a dangling blocking edge;
- a Spec verification that uses the wrong input slice;
- a stale verification hash;
- a `pass` record with an L1 finding;
- a stage that omits an artifact;
- an approval that covers an extra artifact;
- an approval whose stage does not match;
- a missing verification record;
- a blocked report;
- a state that is not `done`;
- a legacy two-stage state;
- an unknown state key.

### Documentation

- `README.md`: the skill description names the five stages and fresh-context gates.
- `CHANGELOG.md`: the flow change and the stronger state check.
- `docs/feature/v0.8/task-definition-verify-gates/discussion.md` and this plan.

## Acceptance

1. `SKILL.md` has no one-pass Plan language. It stops at every stage for verification; approval is recorded only at Requirement, Plan (Tickets), and Report.
2. Every producing stage has a script gate and a fresh-context verification record. The three approval gates have an approval entry.
3. The Spec verifier receives only `code-plan.md` and the Spec. The ticket verifier receives only the Spec and its tickets.
4. Only L1 findings ask the user. L2 fixes are re-verified without a user turn. L3 findings are recorded.
5. `check_plan.py --stage` catches the seeded structural defects at the stage that owns them.
6. `check_verify.py` rejects a wrong slice, a stale input hash, a `pass` with an L1 or L2 finding, and a record that does not name a fresh verifier.
7. `check_state.py` rejects a missing or extra approval artifact, an approval owned by the wrong gate, an uncovered plan artifact, a stale verification, a blocked report, and a status other than `done`.
8. A legacy two-stage workspace still passes `check_state.py`.
9. `uv run pytest` passes.
10. A fresh-context Spec verifier on a one-Feature fixture writes a record that passes `check_verify.py --stage specs`, uses only the Code Plan and the Spec, and assigns levels the author can act on.

## Verification

```sh
uv run pytest
python3 skills/task-definition/scripts/check_plan.py --stage all <workspace>
python3 skills/task-definition/scripts/check_verify.py <workspace>
python3 skills/task-definition/scripts/record_approval.py <workspace> --stage requirement --id A001 --said "..."
python3 skills/task-definition/scripts/record_approval.py <workspace> --stage tickets --id A002 --said "..."
python3 skills/task-definition/scripts/record_approval.py <workspace> --stage final-check --id A003 --said "..."
python3 skills/task-definition/scripts/check_state.py <workspace>
```

`docs/verification/2026-12-14-task-definition-verify-gate-smoke.md` records the fresh-context Spec verifier smoke test. The full five-stage agent run with three approval gates is part of the benchmark follow-up; the benchmark harness still expects the older approval gate.

## Follow-up

The benchmark is a separate change:

- `benchmark/task-definition/bench.py` approves only after the brief, code plan, Specs, and tickets exist, and maps every approval to `plan` or `review`. It must approve the stage named in `Approval: <stage>` and check that stage's artifacts.
- `checks/protocol.py` must accept the v3 state and verification records.
- `tests/task_definition_helpers.py` must build v3 fixtures.
- `checks/grade.py` should measure whether each stage verification exists, passes, and is fresh, and whether seeded defects are caught at the stage rather than only in the final report.
- A small live batch records the new baseline.
