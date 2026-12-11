# Task Definition Workflow - Stage Boundary Specification

**Received:** 2026-12-10
**Document:** SEK Workflow, Stage Boundary Specification v1.0 (Proposed)
**Note:** Stored as supplied, without edits. The requirement is in `requirement-source.md`, the design in `design-spec.md`, the analysis in `discussion.md`.

---

# SEK Workflow - Stage Boundary Specification

**Version:** 1.0
**Status:** Proposed
**Date:** 2026-12-10

---

## 1. Purpose

This document defines the responsibility boundaries, goals, and delivery contracts of each Stage in the SEK Task Definition Workflow.

Core principle:

**Each Stage is a unit of work with a clear goal, standardized input, standardized output, and handoff conditions.**

A Stage is not just a collection of execution steps. It is the Handoff Contract between different work phases in the Workflow.

Clear Stage boundaries enable:

1. Quality Control: control the delivery quality of each phase.
2. Responsibility Isolation: each phase owns one clear work goal.
3. Standardized Handoff: phases hand off work through standardized artifacts.
4. Human Control: the user can review and approve at key points.
5. Replaceability: the execution method inside a phase can change without affecting other phases.
6. Recoverability: when a phase fails or must be re-run, the whole Workflow does not need to be redone.

---

## 2. Core Design Principles

### 2.1 Stage Defines the Contract

A Stage defines:

- Goal: what problem the current phase must solve.
- Input Contract: what input the current phase accepts.
- Output Contract: what the current phase must deliver.
- Constraints: what rules must be followed during execution.
- Quality Criteria: how to judge artifact quality.
- Handoff Criteria: what conditions must be met before handing off to the next phase.

A Stage does not specify every internal execution detail.

### 2.2 Skill Defines the Execution

A Skill defines how the Agent performs a specific piece of work.

For example:

```text
Stage: Requirement Discovery
    |
    ├── Skill: requirement-extraction
    ├── Skill: ambiguity-detection
    ├── Skill: requirement-clarification
    └── Skill: requirement-validation
```

A Stage can use multiple Skills.

A Skill can be reused by multiple Stages.

A Skill owns the method for a specific task. It does not decide whether the Workflow may move to the next phase.

### 2.3 Workflow Defines the Orchestration

A Workflow defines:

- The execution order of Stages.
- Dependencies between Stages.
- Stage transition conditions.
- Strict / Adaptive execution strategy.
- Human Approval Gates.
- Failure, recovery, and re-execution strategy.

### 2.4 Artifact Defines the Handoff

Stages hand off work through standardized Artifacts.

The next Stage depends only on what the previous Stage committed to deliver. It does not depend on how that Stage executed internally.

For example:

```text
Stage 1: Requirement Discovery
            |
            | Output: Requirement Brief
            v
Stage 2: Feature Specification
            |
            | Output: Feature Spec
            v
Stage 3: Ticket Decomposition
            |
            | Output: Development Tickets
            v
Development Ready
```

As long as the Artifact Contract stays compatible, the Skills inside a Stage, the execution order, and even the Coding Agent can be replaced.

---

## 3. Stage Contract Structure

Each Stage must have the following standard definition.

| Field | Description |
|---|---|
| ID | Unique Stage identifier |
| Name | Stage name |
| Goal | The objective the Stage must achieve |
| Input Contract | The standardized input the Stage receives |
| Execution Scope | The scope of work the Stage owns |
| Constraints | Execution constraints and responsibility boundaries |
| Skills | Skills the Stage may use |
| Output Contract | The standardized artifacts it must deliver |
| Quality Criteria | Standards for checking artifact quality |
| Handoff Criteria | Conditions that allow handoff |
| Human Gate | Whether user approval is required |

Where:

- Goal defines why the Stage exists.
- Input Contract defines what it depends on.
- Execution Scope defines what it is responsible for.
- Output Contract defines what it commits to deliver.
- Quality Criteria define how quality is checked.
- Handoff Criteria define whether it may move to the next phase.

---

## 4. Stage Definitions

The core of the Task Definition Workflow has three main Stages.

```text
User Requirement
       |
       v
+----------------------------+
| Stage 1                    |
| Requirement Discovery      |
|                            |
| What & Why                 |
+----------------------------+
       |
       | Requirement Brief
       v
+----------------------------+
| Stage 2                    |
| Feature Specification      |
|                            |
| What Exactly               |
+----------------------------+
       |
       | Feature Specs
       v
+----------------------------+
| Stage 3                    |
| Ticket Decomposition       |
|                            |
| How to Implement           |
+----------------------------+
       |
       | Development Tickets
       v
 Development Ready
```

---

## 5. Stage 1: Requirement Discovery

### 5.1 Goal

**What & Why**

Understand the problem the user actually wants to solve. Identify the business goal, the intent of the requirement, the known facts, and the business constraints.

Turn a vague natural-language requirement into a structured Requirement Brief that the user can confirm.

### 5.2 Input Contract

Supported inputs:

- Natural-language description from the user.
- PRD.
- Markdown documents.
- Existing business requirement documents.
- Related project background material.

### 5.3 Execution Scope

Stage 1 is responsible for:

1. Understanding the user's business goal.
2. Identifying the problem to solve.
3. Extracting Functional Requirements.
4. Identifying Business Constraints.
5. Identifying Actors.
6. Identifying Desired Outcomes.
7. Recording business decisions that are already clear.
8. Finding requirement ambiguities and conflicts.
9. Asking the user the necessary clarification questions.
10. Recording unresolved questions.

### 5.4 Responsibility Boundary

Stage 1 is responsible for determining:

- What problem the user wants to solve.
- Why this feature is needed.
- Who will use this feature.
- What result is expected.
- Which business rules are already clear.
- Which business decisions are not yet settled.

Stage 1 does not design the complete system behavior.

It does not cover:

- Detailed state machine design.
- Complete exception handling strategy.
- API design.
- Database design.
- Concurrency handling approach.
- Specific technical implementation approach.

Later Stages are responsible for these.

### 5.5 Output Contract

**Artifact: Requirement Brief**

Recommended contents:

```yaml
requirement:
  id: REQ-001
  title: Claim Campaign Reward

  problem: >
    Users cannot safely claim campaign rewards.

  business_goal: >
    Allow eligible users to claim rewards safely and accurately.

  actors:
    - user
    - admin

  desired_outcomes:
    - Eligible users can claim rewards.
    - A user cannot claim the same reward repeatedly.

  known_requirements:
    - Users must satisfy eligibility conditions.

  business_constraints:
    - Each user can claim a reward only once.

  confirmed_decisions:
    - Duplicate claims are not allowed.

  assumptions: []

  open_questions:
    - Can administrators revoke issued rewards?

  acceptance_expectations:
    - Eligible users can successfully claim rewards.
    - Duplicate requests must not cause duplicate issuance.
```

Notes:

- `known_requirements`: requirements the user stated explicitly.
- `business_constraints`: business constraints that are already clear.
- `confirmed_decisions`: business decisions the user has confirmed.
- `assumptions`: inferences or assumptions still awaiting confirmation.
- `open_questions`: questions not yet resolved.

### 5.6 Quality Criteria

Check:

- Does it cover the user's original requirement?
- Does it understand the business goal accurately?
- Does it identify the important business constraints?
- Does it separate facts from assumptions?
- Does it identify the key ambiguities?
- Is there any business decision that the user has not confirmed?

### 5.7 Handoff Criteria

Conditions to enter Stage 2:

1. The core business goal is clear.
2. The key requirements have been extracted.
3. The important business constraints have been recorded.
4. The key ambiguities are resolved or explicitly marked.
5. The Requirement Brief structure is complete.
6. The review requirements of the current Workflow Mode are met.

Unresolved questions do not necessarily block handoff. However, they must be marked explicitly, and Stage 2 decides whether they affect the reliability of the Spec.

### 5.8 Human Gate

Strict:

- The Requirement Brief must be reviewed and approved by the user.

Adaptive:

- The Agent may continue once the requirement is clear.
- When a key business decision is unclear, the Agent must ask the user.
- Important requirement assumptions must not be treated as confirmed facts.

---

## 6. Stage 2: Feature Specification

### 6.1 Goal

**What Exactly**

Turn the Requirement Brief into a complete, explicit, and verifiable Feature Specification.

Define what behavior the system should show in each business scenario.

### 6.2 Input Contract

Main inputs:

- Requirement Brief.
- Approved Code Plan (if applicable).
- Project context.
- Relevant Engineering Rules.
- Existing architecture and business documents.

### 6.3 Execution Scope

Stage 2 is responsible for:

1. Analyzing the Requirement Brief.
2. Dividing the requirements into reasonable Features.
3. Defining the Scope of each Feature.
4. Defining Functional Behavior.
5. Defining Business Rules.
6. Defining State Transitions (where applicable).
7. Defining Error Handling.
8. Analyzing Edge Cases.
9. Defining Acceptance Criteria.
10. Identifying missing requirements and business rule conflicts.
11. Asking the user the necessary business questions.

### 6.4 Responsibility Boundary

Stage 2 is responsible for defining:

- How the system should behave.
- What happens after the user performs an action.
- What behavior is allowed in each state.
- When an operation succeeds or fails.
- How boundary conditions are handled.
- How to judge that the feature works as expected.

Stage 2 may infer the necessary behavior boundaries, but it must not decide unconfirmed business rules on its own.

For example:

The Requirement Brief says:

```text
A user cannot claim the same reward repeatedly.
```

The Spec phase must further define:

- What counts as a repeated claim?
- How are two concurrent requests judged?
- What result is returned when a request is made again after a claim has already succeeded?
- Is it allowed to retry after a failed claim?

Technical implementation can be settled in later Stages, but business behavior must be made explicit in the Spec.

If an unconfirmed business decision is involved, Stage 2 must ask a question instead of choosing an answer itself.

Stage 2 is not responsible for:

- Specific database implementation.
- Specific API technical design.
- Code changes.
- Specific ticket splitting.
- The TDD execution process.

### 6.5 Output Contract

**Artifact: Feature Spec**

Basic structure:

```markdown
# Feature: Campaign Reward Claim

## 1. Goal

## 2. Scope

## 3. Out of Scope

## 4. User Stories

## 5. Functional Requirements

## 6. Business Rules

## 7. State Transitions

## 8. Error Handling

## 9. Edge Cases

## 10. Acceptance Criteria

## 11. Dependencies

## 12. Technical Constraints

## 13. Open Questions
```

Core relationship:

**One Feature = One Spec**

Each Feature must have one primary Spec.

### 6.6 Quality Criteria

Check:

- Does the Spec cover the Requirement Brief?
- Is there any business rule that has not been confirmed?
- Is the functional behavior explicit?
- Are the states and state transitions complete (where applicable)?
- Is abnormal behavior defined?
- Are the Edge Cases handled?
- Are the Acceptance Criteria verifiable?
- Are the Scope and Out of Scope explicit?
- Are there any behavior definitions that contradict each other?

### 6.7 Handoff Criteria

Conditions to enter Stage 3:

1. Feature boundaries are clear.
2. Business behavior definitions are complete.
3. The important business rules are confirmed.
4. The Acceptance Criteria are verifiable.
5. Key conflicts are resolved.
6. The Spec and the Requirement Brief are consistent.
7. The review requirements of the current Workflow Mode are met.

### 6.8 Human Gate

Strict:

- Each Feature Spec is reviewed by the user when it is complete.
- Ticket Decomposition may start only after the user approves.

Adaptive:

- The Agent may generate multiple Feature Specs in sequence.
- Key decisions that involve business behavior or business rules must be confirmed by the user.
- The final Spec must meet the unified quality standard.

---

## 7. Stage 3: Ticket Decomposition

### 7.1 Goal

**How to Implement**

Split the approved Feature Spec into development tasks that can be executed independently, tested, and delivered.

### 7.2 Input Contract

Main inputs:

- Approved Feature Specs.
- Code Plan.
- Project Context.
- Existing Codebase.
- Engineering Rules.
- Technical Constraints.

### 7.3 Execution Scope

Stage 3 is responsible for:

1. Analyzing the Feature Spec.
2. Identifying the development work needed for implementation.
3. Splitting the work into reasonable Tickets.
4. Defining the execution scope of each Ticket.
5. Defining dependencies between Tickets.
6. Determining the suggested execution order.
7. Providing technical implementation guidance.
8. Designing the testing strategy.
9. Suggesting a TDD approach based on the nature of the task.

### 7.4 Responsibility Boundary

Stage 3 is responsible for defining:

- Which modules need to change.
- Which development work needs to be done.
- How the Tickets are split.
- Which tasks have dependencies.
- How to verify the implementation result.
- Which testing strategy fits.

Stage 3 may propose a technical approach, but it must not change approved business behavior through a Ticket.

If Stage 3 finds that the Spec cannot be implemented or has a significant omission, it must raise a change request and return the work to Stage 2.

### 7.5 Output Contract

**Artifact: Development Tickets**

Suggested structure:

```markdown
# T001 - Implement Reward Eligibility Check

## Parent Feature

F001 - Campaign Reward Claim

## Objective

Implement eligibility validation.

## Context

Relevant requirements and business rules.

## Scope

What this ticket should implement.

## Out of Scope

What this ticket must not implement.

## Requirements

Relevant Spec requirements.

## Dependencies

Other tickets required before execution.

## Implementation Guidance

Suggested technical approach.

## Testing Strategy

Suggested test cases and TDD approach.

## Acceptance Criteria

Conditions that must be satisfied.

## Completion Criteria

Conditions for considering this ticket complete.
```

Core relationship:

**One Feature Spec = N Development Tickets**

### 7.6 Quality Criteria

Check:

- Are the important requirements in the Spec covered?
- Is any development work missing?
- Is the Ticket Scope explicit?
- Does the Ticket go beyond the Spec?
- Are the dependencies complete?
- Is there any circular dependency?
- Do the Acceptance Criteria match the Spec?
- Can the testing strategy verify the related behavior?
- Is the Ticket independent enough for a Coding Agent to execute?

### 7.7 Handoff Criteria

Conditions to enter Development Ready:

1. Every Feature has corresponding Tickets.
2. Every important Spec Requirement has a corresponding implementation task or an explicit way of handling it.
3. Dependencies between Tickets are explicit.
4. No circular dependencies exist.
5. Ticket acceptance criteria match the Spec.
6. No business requirement has changed without approval.
7. The final consistency check passes.
8. The user's final approval requirement is met.

### 7.8 Human Gate

Strict:

- Review is required after Ticket Decomposition is complete.
- The user must approve after the final consistency check.

Adaptive:

- The Agent may split Tickets in sequence.
- When a major problem affecting scope, dependencies, or business behavior is found, the Agent must request confirmation.
- Development Ready still requires the unified approval standard.

---

## 8. Cross-Stage Decision Authority

All Stages must follow the same decision authority principle.

The Agent does not have the authority to decide business requirements on the user's behalf.

Information falls into three types:

| Type | Description | Agent Behavior |
|---|---|---|
| Confirmed Facts | Facts confirmed by the user or an authoritative document | May be used directly |
| Derived Information | Conclusions inferred from existing information | May be proposed, and the basis of the inference must be marked |
| Unconfirmed Decisions | Business decisions not yet confirmed | Must ask the user; must not decide on its own |

### 8.1 No Silent Business Decisions

The Agent must not:

- Write an assumption as a confirmed requirement.
- Treat a technical preference as a business rule.
- Change approved business behavior on its own.
- Hide unresolved problems so the process can continue.
- Introduce new, unapproved business requirements in a Ticket.

### 8.2 Change Proposal

If a later Stage finds a problem in an upstream artifact:

1. State the problem found.
2. State the cause of the problem.
3. State the affected Requirement, Feature, Spec, or Tickets.
4. Propose a change.
5. Wait for the user to confirm any necessary business change.
6. Update the affected Artifacts.
7. Re-run the relevant quality checks.

Not every Stage must run again from the beginning. Only the affected content is reprocessed.

---

## 9. Workflow, Stage, Skill, Rules and Artifact

The responsibilities of these five core concepts must be clearly separated.

| Concept | Responsibility |
|---|---|
| Workflow | Defines the overall process, Stage order, and transition strategy |
| Stage | Defines the phase goal, boundaries, and handoff contract |
| Skill | Defines how specific work is executed |
| Rules | Defines the standards that must be followed during execution |
| Artifact | Defines what is delivered in a standardized way between Stages |

Overall relationship:

```text
                    Workflow
                        |
          +-------------+-------------+
          |             |             |
        Stage 1       Stage 2       Stage 3
          |             |             |
        Skills        Skills        Skills
          |             |             |
        Rules         Rules         Rules
          |             |             |
      Artifact 1    Artifact 2    Artifact 3
          |             |             |
          +-------------+-------------+
                        |
                 Development Ready
```

---

## 10. Strict and Adaptive Compatibility

The Stage Contract is the shared foundation of both Workflow Modes.

The two modes must not have two different sets of Stage definitions.

The only difference is the execution strategy.

| Capability | Strict | Adaptive |
|---|---|---|
| Stage Definition | Shared | Shared |
| Input Contract | Required | Required |
| Output Contract | Required | Required |
| Quality Criteria | Required | Required |
| Stage Order | Predefined | Conditionally adjustable |
| Skill Execution | Constrained | Flexible within constraints |
| Stage Skipping | Not allowed by default | Allowed with explicit conditions |
| Human Approval | Stage-by-stage | Key decisions and final approval |
| Artifact Consistency | Required | Required |

Whichever mode is used, the quality and handoff requirements of the final artifacts must not be lowered.

---

## 11. Final Design Principles

The SEK Workflow must follow these principles:

1. Stage is a Contract, not just a Task: a Stage is a handoff contract, not only a task list.
2. Workflow Controls Transitions: the Workflow controls how Stages transition.
3. Skills Define Execution: Skills own the specific execution methods.
4. Artifacts Enable Handoff: Stages hand off work through standardized artifacts.
5. Quality Before Handoff: an artifact may be handed off only after it meets the quality conditions.
6. Business Decisions Belong to Users: the authority over business decisions belongs to the user.
7. Internal Execution Is Replaceable: the execution method inside a Stage can be replaced.
8. Strict and Adaptive Share Contracts: both modes share the same Stage Contract.
9. Changes Must Be Traceable: changes to approved artifacts must be traceable.
10. Failed Stages Must Be Recoverable: after a Stage fails or changes, it should be possible to recover locally.

---

## 12. Next Step

The next step is to define the Workflow Orchestration Specification.

It must clarify:

1. How the Workflow organizes and invokes Stages.
2. How Artifacts are passed between Stages.
3. How to determine whether a Stage can start.
4. How to determine whether a Stage is complete.
5. How to run the Human Approval Gate.
6. How to recover after a Stage fails.
7. How to identify affected downstream Stages after an Artifact changes.
8. How Strict and Adaptive control execution of the same Stage Contract.

**Final goal: build an Engineering Workflow driven by explicit handoff contracts that is verifiable, recoverable, and replaceable.**
