# SEK Workflow: Stage Boundary Specification

**Version:** 2.0
**Status:** Superseded
**Date:** 2026-12-10
**Supersedes:** `stage-spec.md` (v1.0)
**Superseded by:** `docs/feature/v0.8/task-definition-verify-gates/` and `skills/task-definition/workflow.yaml` version 3
**Decisions:** `discussion.md`

v1.0 defined three Stages. It treated the Code Plan as the input to Stage 2, but no Stage produced it. v2.0 rewrites the spec around the confirmed five-stage model and writes the decisions already made into the contract.

---

## 1. Model

```text
Requirement
    │  requirement-brief.md
    ▼
Code Planning
    │  code-plan.md (Feature DAG + Global Constraints)
    ▼
Spec Definition
    │  specs/F001.md, specs/F002.md ...
    ▼
Ticket Breakdown
    │  tickets/T001.md ...
    ▼
Consistency Check
    │  reports/consistency-report.md
    ▼
Development Ready
```

- The first four Stages build vertically: each Stage consumes the output of the previous one and produces what the next one needs.
- The fifth Stage verifies horizontally: it reads all artifacts, checks that the chain closes, and does not decompose further.
- So Consistency Check is an independent Stage, not the tail end of Ticket Breakdown.

The Feature DAG is produced in Code Planning. The Ticket DAG is produced in Ticket Breakdown. A Spec is the detailed behavior contract for a Feature.

---

## 2. Workspace

One requirement, one workspace.

```text
.sek/planning/<requirement-slug>/
├── requirement-brief.md
├── code-plan.md
├── specs/
│   ├── F001-<slug>.md
│   └── F002-<slug>.md
├── tickets/
│   ├── T001-<slug>.md
│   └── T002-<slug>.md
├── reports/
│   └── consistency-report.md
└── metadata/
    └── workflow.yaml
```

- `<requirement-slug>` is generated from the requirement name in kebab-case and declared at creation.
- Feature and Ticket numbers start at `F001` and `T001` within each workspace. They do not carry across workspaces.
- A second requirement creates a second directory. It does not overwrite the first.

---

## 3. Stage Contract Fields

Each Stage must define the following fields.

| Field | Description |
|---|---|
| ID | Unique identifier of the Stage |
| Goal | The problem the Stage must solve |
| Input Contract | The standardized input it accepts |
| Execution Scope | The work it is responsible for |
| Constraints | Responsibility boundaries and prohibited actions |
| Skills | The Skills it may use |
| Output Contract | The artifacts it must deliver |
| Quality Criteria | How to judge the quality of the artifacts |
| Handoff Criteria | The conditions that must be met before handing off to the next Stage |
| Human Gate | The step where the user approves |

The Stage defines the contract, the Skill defines the execution method, the Workflow defines the flow, and the Artifact defines the handoff content. The four responsibilities do not overlap.

---

## 4. Stage 1: Requirement

### 4.1 Goal

**What & Why**

Understand the problem the user actually wants to solve. Turn vague input into a structured Requirement Brief that the user can confirm.

### 4.2 Input Contract

- A natural-language description from the user.
- A PRD, Markdown file, or existing requirement document.
- Relevant project background.

### 4.3 Execution Scope

1. Understand the business goal.
2. Identify the problem to solve.
3. Extract Functional Requirements.
4. Identify Business Constraints.
5. Identify Actors and Desired Outcomes.
6. Record the business decisions already confirmed.
7. Find ambiguities and conflicts.
8. Ask the user the necessary clarifying questions.
9. Record the open questions that remain unresolved.

The interview rules follow `requirements-analysis`: ask one decision at a time, give a recommendation with its reasoning first, and do not ask the user for facts that can be read from the repository.

### 4.4 Constraints

Do not design system behavior. Do not design the state machine, API, database, or concurrency approach. Those belong to later Stages.

Do not write assumptions as confirmed requirements.

### 4.5 Output Contract

**Artifact:** `requirement-brief.md`

```markdown
# Requirement REQ-001: <title>

## Problem

## Business Goal

## Actors

## Known Requirements

## Business Constraints

## Confirmed Decisions

## Assumptions

## Open Questions

## Acceptance Expectations
```

- `Confirmed Decisions`: decisions the user explicitly confirmed.
- `Assumptions`: content the agent inferred that the user has not confirmed. It must stay here and must not be mixed into Known Requirements.
- `Acceptance Expectations`: business-level expected outcomes. Stage 3 expands them into acceptance criteria.

### 4.6 Quality Criteria

- Covers the user's original requirement.
- The business goal is accurate.
- Important business constraints are recorded.
- Facts and assumptions are kept separate.
- Key ambiguities are identified.
- No unconfirmed business decision is written as a fact.

### 4.7 Handoff Criteria

1. The core business goal is clear.
2. Key requirements have been extracted.
3. Important business constraints are recorded.
4. Key ambiguities are resolved, or explicitly marked as Open Questions.
5. The Requirement Brief structure is complete.
6. The review requirements for the current mode are met.

Unresolved questions may be handed off, but they must stay in `Open Questions`. Stage 2 decides whether they affect how Features are split.

### 4.8 Human Gate

- **Strict**: the user must approve the Requirement Brief.
- **Adaptive**: work may continue once the goal is clear. Unconfirmed decisions that affect business behavior must be asked about. Final approval still happens in Stage 5.

---

## 5. Stage 2: Code Planning

### 5.1 Goal

**How to Split**

Split the requirement into a Feature-level task graph. This matches the first step a developer takes after a product owner describes a requirement: decide which parts to build and in what order.

### 5.2 Input Contract

- `requirement-brief.md`.
- Project structure, tech stack, and existing modules.
- Engineering Rules from `team/` and `tech/`.
- Existing architecture documents and ADRs.

### 5.3 Execution Scope

1. Split the requirement into Features.
2. Write a one-sentence boundary for each Feature.
3. Identify dependencies between Features and form a DAG.
4. Determine the suggested implementation order.
5. Record global constraints that span Features (from Rules and the existing architecture).
6. Record open questions found during the split.

### 5.4 Constraints

- Split by business capability. Do not split mechanically by file, table, technical layer, or delivery channel.
- The same actor, the same outcome, and different delivery channels make one Feature. Different credentials, rules, errors, or security handling make different Features.
- A simple requirement may have only one Feature.
- Do not write the internal behavior of a Feature. That belongs to Stage 3.
- Do not split Tickets. That belongs to Stage 4.
- Do not write code or make specific technology choices.

### 5.5 Output Contract

**Artifact:** `code-plan.md`

```markdown
# Code Plan: <requirement title>

## Goal

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | Phone number login | Phone number + verification code login only | Users can complete phone number login |
| F002 | Email login | Email + password login only | Users can complete email login |

## Split Rationale

- **F001**: separate from F002 because the credentials, error paths, and security rules differ.
- **F002**: shares the session with F001, but input, errors, and rate limiting differ.

## Feature Dependencies

F001 ──> F003
F002 ──> F003

## Suggested Order

## Global Constraints

## Open Questions
```

- `Boundary` states in one sentence what the Feature covers and what it does not, to keep later Specs from overlapping.
- `Split Rationale` has one line per Feature. It states how the Feature differs from its neighbors: actor, outcome, or behavior contract.
- `Feature Dependencies` must be a DAG. If there is a cycle, stop at Stage 2 and do not move to the next Stage.
- `Global Constraints` lists only engineering constraints that span Features, for example "must reuse the existing session module." Concrete implementation is left to Specs and Tickets.

### 5.6 Quality Criteria

- Every Known Requirement maps to at least one Feature.
- No Feature lacks a source requirement.
- Each Feature has a line of split rationale.
- Feature boundaries do not overlap.
- Dependencies are complete and contain no cycles.
- The implementation order is consistent with the dependencies.
- Every global constraint can point to its source (which Rule or which existing module).

### 5.7 Handoff Criteria

1. The Feature list is complete.
2. Each Feature has a one-sentence boundary.
3. Dependencies form a DAG with no cycles.
4. The implementation order is given.
5. Global constraints are recorded.
6. There is no conflict with the Requirement Brief.

### 5.8 Human Gate

- **Strict**: the user confirms the Feature split and the dependency graph.
- **Adaptive**: a single-Feature requirement may merge this Stage into Stage 1. When a second Feature appears, stop and have the user confirm, or upgrade to Strict.

---

## 6. Stage 3: Spec Definition

### 6.1 Goal

**What Exactly**

Write one Spec for each Feature in the Code Plan. Define what behavior the system should exhibit.

**One Feature = One Spec.**

### 6.2 Input Contract

- The Feature list and boundaries from `code-plan.md`.
- `requirement-brief.md`.
- Project context, relevant Rules, domain vocabulary, and ADRs.

### 6.3 Execution Scope

1. Write the Feature's goal and scope.
2. Define Functional Behavior.
3. Define Business Rules.
4. Define State Transitions (where applicable).
5. Define Error Handling.
6. Analyze Edge Cases.
7. Define verifiable Acceptance Criteria.
8. Draw the test seams, confirm them with the user, and record them (following the Testing Decisions from `to-spec`).
9. Mark dependencies on other Features.
10. Record open questions.

### 6.4 Constraints

- Ask about business decisions whose behavior is unclear. Do not choose on your own.
- Do not write concrete file paths or code snippets, since they go stale quickly. Exception: state machines, schemas, and type definitions already fixed in a prototype may be inlined, with a note of their source.
- Do not do database implementation, API technical design, Ticket breakdown, or TDD execution.
- Do not introduce Features beyond the Code Plan.

### 6.5 Output Contract

**Artifact:** `specs/F00N-<slug>.md`

```markdown
# Feature Spec F001: <name>

## Problem

## Goal

## Scope

## Out of Scope

## User Stories

## Functional Requirements

## Business Rules

## State Transitions

## Error Handling

## Edge Cases

## Acceptance Criteria

## Testing Decisions

## Dependencies

## Open Questions
```

- `Acceptance Criteria` describe observable results. Do not write "which component was added."
- Acceptance criteria must be numbered (AC-01, AC-02) so that Tickets and the consistency check can reference them.
- `Testing Decisions` records the test seams confirmed with the user, for reuse in Stage 4 and later implementation.
- `Dependencies` refers to Feature-level dependencies from the Code Plan.

### 6.6 Quality Criteria

- Covers all requirements of the corresponding Feature.
- User stories and acceptance criteria are verifiable.
- All business rules are confirmed.
- State transitions are complete (where applicable).
- Exceptions and boundaries are defined.
- Scope and Out of Scope are explicit.
- No behaviors contradict each other.
- No file paths or code snippets.
- No Feature beyond the scope of the Code Plan.

### 6.7 Handoff Criteria

1. Feature boundaries are clear.
2. Behavior definitions are complete.
3. Important business rules are confirmed.
4. Acceptance Criteria are verifiable.
5. Key conflicts are resolved, or marked as Open Questions.
6. The Spec is consistent with the Requirement Brief and the Code Plan.
7. The review requirements for the current mode are met.

### 6.8 Human Gate

- **Strict**: each Spec is approved separately. Changing one Spec does not require re-approving the others.
- **Adaptive**: several Specs may be written in a row. Unconfirmed decisions that affect business behavior or business rules must be asked about. Final approval still goes through Stage 5.

---

## 7. Stage 4: Ticket Breakdown

### 7.1 Goal

**How to Build**

Split each approved Spec into development tasks that can be executed independently, demonstrated, and verified.

### 7.2 Input Contract

- Approved Specs.
- `code-plan.md`.
- Project context and existing code.
- Engineering Rules.
- Technical constraints.

### 7.3 Execution Scope

1. Split each Spec into Tickets.
2. Each Ticket is a vertical slice that cuts through all the layers it needs.
3. Define Blocked by dependencies.
4. Determine the execution order.
5. Map each User Story and Acceptance Criterion to a Ticket. Flag any uncovered item immediately.
6. Propose implementation guidance and a testing strategy.
7. Do a prefactor first when needed.

### 7.4 Constraints

- Do not change approved business behavior through a Ticket. If a Spec turns out to be unimplementable or incomplete, raise a Change Proposal and return to Stage 3.
- A Ticket is the smallest unit of delivery that can be verified independently, not the smallest unit of code. It may span files, modules, or layers.
- Do not write concrete file paths or code snippets. The same rule as Stage 3 applies.
- Dependencies are recorded only as Blocked by. Do not distinguish Required from Optional. A relationship that does not block anyone is not a dependency.
- Do not force a wide-scope refactor (one mechanical change that touches the whole repository) into a vertical slice. Split it into a group of Tickets using expand-contract.

Before writing Tickets, run them through these merge tests:

- If two Tickets cannot each be verified independently, merge them.
- If two Tickets always change together, merge them.
- If one Ticket changes only one layer and another changes only a different layer, they are one vertical slice.
- A prefactor Ticket stands alone only when it blocks a named AC and merging it would mix two concerns. The Ticket must name that AC.

Three more rules:

- Tests ship with the behavior Ticket. A standalone testing Ticket is used only for cross-cutting verification, a contract matrix, or legacy coverage, and it must state which ACs it verifies.
- Reuse the project's existing runnable system. Build a walking skeleton only for a new system or a new deployable component. A new Feature in an existing system starts with a tracer bullet.
- When one AC spans several Tickets, assign one Ticket or one integration check to own its end-to-end verification. Coverage without a verification owner does not count as coverage.

### 7.5 Output Contract

**Artifact:** `tickets/T00N-<slug>.md`

```markdown
# T001: <title>

## Parent Feature

F001 - <name>

**Type:** feature | foundation | integration | refactor | migration | testing

## What to Build

End-to-end behavior. Describe, from the user's perspective, what can be done once this Ticket is complete.

## Why This Is a Separate Ticket

One sentence: what it delivers, why a neighboring Ticket cannot absorb it, and otherwise it would mix two concerns or lose independent verification.

## Scope

## Out of Scope

## Requirements

Referenced Spec items and Acceptance Criteria numbers.

## Blocked by

- T000 / None, can start immediately

## Implementation Guidance

## Testing Strategy

## Acceptance Criteria

## Completion Criteria
```

#### Criteria for a Vertical Slice

- It cuts through all the layers this path needs, not just one layer.
- It can be demonstrated or verified on its own once complete.
- It can be finished within one clean context window.
- Prefactor comes first.

#### Merge Tests

- If it cannot be verified independently, merge.
- If it always changes together with another, merge.
- If each changes one layer, combine them into one vertical slice.
- A prefactor stands alone only when it blocks a named AC and merging it would mix two concerns.

Example: phone number login.

- Split by layer (rejected): T001 send-code API, T002 validation logic, T003 login API. Each one cannot run on its own.
- Vertical slice (adopted): T001 delivers the full phone number + verification code login path, including sending the code, validating it, logging in, and tests. Once complete, a user can actually log in.

### 7.6 Quality Criteria

- Every User Story and Acceptance Criterion is covered by a Ticket, or has an explicit note that it is not being done.
- Each Ticket has a type and a line explaining "why it must exist separately."
- No Ticket violates the merge tests: it cannot be verified independently, it always changes with another Ticket, or it changes only one layer.
- A prefactor Ticket states which AC it blocks.
- Standalone testing, migration, or foundation Tickets state why they cannot ship with a behavior Ticket.
- Each Ticket is a vertical slice, can be demonstrated, and is a manageable size.
- Blocked by is complete and correct.
- There are no circular dependencies.
- No Ticket exceeds the scope of its parent Spec.
- Each Ticket's Acceptance Criteria match the Spec.
- The testing strategy can verify the corresponding behavior.

### 7.7 Handoff Criteria

1. Every Feature has Tickets.
2. Important requirements in the Spec have a corresponding Ticket or a clear treatment.
3. Dependencies form a DAG with no cycles.
4. Acceptance Criteria match the Spec.
5. No unapproved business changes.
6. The consistency check has no blocking findings.
7. The user gives final approval.

### 7.8 Human Gate

- **Strict**: after the split, the user confirms the granularity, Blocked by relationships, and execution boundaries. The user approves again after Stage 5.
- **Adaptive**: Tickets may be split in a row. Questions that affect scope, dependencies, or business behavior must be asked. Final approval is still required.

---

## 8. Stage 5: Consistency Check

### 8.1 Goal

**Does It Close**

Verify the whole design chain horizontally. Confirm there are no omissions, conflicts, duplicates, or out-of-scope items.

### 8.2 Input Contract

`requirement-brief.md`, `code-plan.md`, all of `specs/`, and all of `tickets/`.

### 8.3 Execution Scope

Check:

1. Whether the Code Plan fully covers the Requirement.
2. Whether the Code Plan introduces unconfirmed requirements.
3. Whether every Feature has a Spec.
4. Whether each Spec covers its Feature's requirements.
5. Whether the Tickets fully implement each Spec.
6. Whether any Ticket exceeds its Spec's scope.
7. Whether the dependencies are complete.
8. Whether there are circular dependencies.
9. Whether any key open questions remain unresolved.
10. Whether the acceptance criteria are consistent from end to end.

**Execution method: adversarial review.**

- 2 to 3 independent reviewers, each reading only the artifacts and not the conclusions of the other reviewers.
- Each reviewer takes one attack angle: coverage (Requirement → Plan → Spec → Ticket), contradiction (between Specs, and between ACs and Tickets), or overreach (Tickets beyond their Spec, infeasible constraints).
- Independence comes from a clean context, not from concurrency. If the host does not support sub-agents, run several passes in sequence, re-reading the artifacts on each pass.
- One synthesizer role merges, de-duplicates, grades according to the rules, and writes the report.
- Only Stage 5 may use multiple reviewers. The first four Stages remain a single Agent.

For the full roles, independence rules, two review rounds, finding structure, report format, and host fallback, see [`consistency-review-workflow.md`](consistency-review-workflow.md).

### 8.4 Output Contract

**Artifact:** `reports/consistency-report.md`

```markdown
# Consistency Report

## Summary

## Findings

### C-01 [blocking] <title>

- Location:
- Evidence:
- Affected artifacts:
- Suggested fix:

### C-02 [advisory] <title>

...

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|

## Result
```

Every finding must include a location and evidence. Do not give an overall score.

### 8.5 Severity

- **blocking**: structural problems. Missing Feature, missing Spec, missing Ticket, broken links, circular dependencies, Ticket overreach, Requirement not covered.
- **advisory**: judgment problems. Unclear wording, undecided boundaries, missing non-functional details.

The check rules determine the severity. The Agent does not decide it on its own.

Blocking items must be fixed and re-checked before entering Development Ready. Advisory items may be approved as they are, but the report must record them as known open items, with a note of who will handle them and when.

### 8.6 Handoff Criteria

1. There are no blocking findings.
2. Every advisory finding has a recorded user decision.
3. The user has approved the report.

### 8.7 Human Gate

Development Ready is entered only after the user approves the report.

---

## 9. Approval Records

Approvals are completed in the conversation. The user does not run commands.

Approvals are written to `metadata/workflow.yaml`, which has three parts:

- `approvals`: approval entries. Each has `id`, `stage`, `status`, `artifacts` (path + sha256), `approved_at`, and `said`.
- `stages`: a summary for each Stage, pointing to the currently valid entries. Use `approval_id` for one entry and `approval_ids` for several.
- `invalidated_by`: the reason for invalidation, written on entries with `status: invalidated`.

```yaml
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
    said: "The requirements look fine, go ahead."
```

Rules:

- One user confirmation produces one approval entry, even if it covers several files.
- A combined Requirement + Code Plan approval under Adaptive is one entry with two artifacts.
- If a file is changed later and its digest no longer matches, the entry is changed to `status: invalidated`, `invalidated_by` states the reason, and the corresponding Stage returns to pending approval.
- Invalidated entries stay in the history. They are not deleted.
- This guarantees both "which version was approved" and "it was not changed after approval."
- It does not guarantee that the approval was actually made by the user in person. For a stronger guarantee, use a commit the user submits themselves (B2).

---

## 10. Strict and Adaptive

Both modes share the same Stage contract. They differ only in execution and review policy.

| Capability | Strict | Adaptive |
|---|---|---|
| Stage definition | Shared | Shared |
| Input / Output / Quality | Must be met | Must be met |
| Stage order | Fixed | Adjustable |
| Stage merging | Not allowed | Allowed under explicit conditions |
| Human review | Every Stage | Key decisions + final approval |
| Artifact consistency | Required | Required |

Merge and skip conditions for Adaptive:

- Single-Feature requirement: Stage 2 may merge into Stage 1, and the Code Plan reduces to one Feature line.
- Stage 1, the Spec in Stage 3, and the approval in Stage 5 cannot be skipped.
- Stage 4 cannot be skipped. It produces at least one Ticket.
- If a second Feature is found during the split, stop and confirm, or upgrade to Strict.

Neither mode may lower artifact quality.

---

## 11. Changes and Partial Re-runs

Approved artifacts must not be changed silently.

Raise a Change Proposal when you find any of the following: incomplete requirements, conflicting business rules, an infeasible approach, a new boundary, or an unreasonable acceptance criterion.

A Change Proposal states:

1. The reason for the change.
2. The content of the change.
3. The affected Requirement, Features, Specs, and Tickets.
4. Whether the dependencies change.
5. Which approvals become invalid as a result.

After the user confirms, re-run only the affected Stages. A full run from the beginning is not required. Approval records are invalidated automatically by digest, so it is clear which artifacts need to be confirmed again.

---

## 12. Decision Rights

| Type | Description | Agent Behavior |
|---|---|---|
| Confirmed Facts | Confirmed by the user or an authoritative document | Use directly |
| Derived Information | Inferred from existing information | May propose, must state its basis |
| Unconfirmed Decisions | Business decisions not yet confirmed | Must ask the user, must not decide on its own |

The Agent must not:

- Write assumptions as confirmed requirements.
- Treat technical preferences as business rules.
- Change approved behavior on its own.
- Hide open questions to keep the process moving.
- Introduce new, unapproved business requirements in a Ticket.

---

## 13. Development Ready

It counts as Development Ready only when all of the following are met:

1. All five Stages are complete.
2. Each Spec has an approval record, and its digest has not been invalidated.
3. The consistency report has no blocking findings.
4. Every advisory finding is recorded and has a decision.
5. The user approves the consistency report.

After that, hand off to the Coding Workflow for execution. The handoff contains `code-plan.md`, the Specs, the Tickets, and their Blocked by relationships. All of these are Markdown files inside the project and do not depend on any external system.

The more detailed handoff format will be aligned after the v0.4 Coding Workflow is defined.

---

## 14. Open Items

The following items were not decided in this version. They do not block the review of the Stage definitions:

- How each reviewer runs its checks internally: deterministic checks, model judgment, or a combination of both.
- The concrete schema of `metadata/workflow.yaml`. What has been decided is one status line per artifact plus an approval digest. The field format is still open.
- Handoff details to the v0.4 Coding Workflow.
- Whether this repository uses this workflow on itself (dogfooding).
