# Task Definition: per-stage verification and approval

**Status:** ready-for-plan
**Release:** v0.8
**Feature:** task-definition-verify-gates

## Problem

The current `task-definition` skill has four artifacts but one writing stage. `references/to-plan.md` says "There is no approval and no stop between steps", so the brief, code plan, Specs, and tickets are written in one pass. The per-stage Gate checklists are self-checks inside that pass, and the only independent review runs at the end.

The earlier five-stage version had per-stage approvals, but it was collapsed in commit `07e3fc0` because incomplete Specs and tickets still passed every gate, and four runs ended with `status: done` while approval ids did not resolve. The failure was not the number of stages. It was that the gates were prose and the state was handwritten.

The workflow needs the sequential shape a human uses: clarify the requirement, review the split, write the Specs, review them, cut the tickets, review them, then check the whole chain. Each review has to happen before the next stage builds on the artifact, and it has to leave evidence.

## Decisions

- **Five stages.** Requirement, Code Plan, Specs, Tickets, Final Check. Each stage produces an artifact or a set of artifacts.
- **Three approval gates.** The user approves Requirement, Plan (recorded at Tickets, covering the Code Plan, every Spec, and every ticket), and Report. Code Plan and Specs are verify-only. A later change invalidates the earliest affected gate and every downstream gate.
- **Verification is separate from approval.** A verification is a quality gate run by a fresh-context subagent. An approval is the user's confirmation, recorded with artifact hashes. A failed verification blocks approval even when the user says yes.
- **Verification input is the adjacent link.** Requirement reads the source and the brief. Code Plan reads the brief and the plan. A Spec verifier reads the Code Plan and that Spec. A ticket verifier reads that Spec and its tickets. The Final Check reads the whole chain.
- **One verifier per unit.** One for Requirement, one for Code Plan, one per Spec, one per Spec's ticket set. All run in fresh contexts. A subagent receives only its input slice plus `references/verify/protocol.md` and its stage guide under `references/verify/`.
- **Three finding levels.** L1 needs a user decision and is the only level that asks. L2 is fixed by the agent and re-verified. L3 is recorded and accepted at approval.
- **The Final Check is adversarial.** Coverage, contradiction, and scope reviewers run in fresh contexts, blocking findings are validated by a reviewer that did not raise them, and a report is approved. Every confirmed blocking finding is L1 because every producing stage is approved.
- **Verification records carry input hashes.** A brief edit makes the Code Plan, Specs, and Tickets verifications stale even when those files did not change. The Final Check refuses stale evidence.
- **The benchmark follows.** This change ships the skill and its scripts first. The task-definition benchmark harness still approves only after all four artifact sets exist, so live runs would stall at the Requirement approval. The harness, protocol, and grader are a follow-up.

## Scope

In scope:

- `skills/task-definition/` workflow, references, assets, and scripts.
- `scripts/check_plan.py` stage modes.
- `scripts/check_verify.py` for verification records and input hashes.
- `scripts/record_approval.py` for approval recording and invalidation.
- `scripts/check_state.py` for approval ownership, artifact coverage, verification freshness, and the report result.
- Tests for clean workspaces and seeded defects.
- A manual walkthrough on a small requirement.
- `README.md`, `CHANGELOG.md`, and this feature's plan.

Out of scope:

- Benchmark harness, protocol, and grader changes.
- A new benchmark baseline.
- Migrating historical benchmark workspaces.
- Any product code.

## Failure cases

- A downstream verifier finds an upstream defect. The owner stage is set to `pending`, every downstream stage is set to `pending`, and the work restarts from the owner. An approved owner needs a Change Proposal.
- A verifier returns `pass` with no checked counts. The gate fails.
- Two fresh verifiers disagree on L1. Treat it as L1 and ask the user.
- A host cannot provide a fresh context. Stop. The workflow does not fake independence.
- The report says `PASS` but still contains a blocking finding. `check_state.py` fails.
- An approval gate covers an extra artifact or misses one. `check_state.py` fails.

## Verification

- `uv run pytest` passes, including the new script tests.
- A clean fixture passes every stage check, every verification check, and the final state check.
- Each seeded defect fails the intended check with a specific message.
- A fresh-context Spec verifier on a one-Feature fixture writes a record that passes `check_verify.py --stage specs` and assigns an actionable level.
- The full five-stage agent run and the three approval gates are measured in the benchmark follow-up.
- The old two-stage state still passes `check_state.py` as a legacy workspace.
