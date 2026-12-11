# Task Definition Workflow - Workflow Design Specification

**Received:** 2026-12-10
**Document:** SEK Task Definition Workflow, Workflow Design Specification v0.1 (Draft)
**Note:** Stored as supplied, without edits. The requirement is in `requirement-source.md`; the analysis is in `discussion.md`.

---

# SEK Task Definition Workflow
## Workflow Design Specification

**Version:** 0.1
**Status:** Draft
**Date:** 2026-12-10

---

## 1. Overview

SEK Task Definition Workflow is a workflow orchestration mechanism that runs inside existing Coding Agents (Codex, Claude Code, OpenCode, etc.).

It is not a new AI Agent product, and it does not reimplement Agents.

Through Workflow, Skills, Rules, and standardized documents, it guides an existing Coding Agent through the process from requirement understanding to development task decomposition.

Core goal:

**Turn a vague requirement into a confirmed, traceable, executable development plan.**

Core artifacts:

```text
Requirement
    ↓
Code Plan
    ↓
Feature Specs
    ↓
Development Tickets
```

Core relationships:

- A project can have multiple Features.
- A Feature corresponds to one main Spec.
- A Feature Spec can be split into N Tickets.
- Tickets can have dependencies on each other.
- All Tickets must be traceable to their Feature and Spec.

---

## 2. Product Positioning

### 2.1 What SEK Provides

SEK provides:

1. Workflow: defines the task execution process.
2. Skills: define how each stage is executed in detail.
3. Rules: provide team and tech stack engineering standards.
4. Artifact Schema: defines standardized artifact formats.
5. Verification: checks the completeness and consistency of artifacts from each stage.

### 2.2 What SEK Does Not Provide

SEK does not:

- Implement its own LLM Agent.
- Implement the low-level capabilities of the Coding Agent.
- Replace Codex, Claude Code, or similar tools.
- Decide business requirements that the user has not confirmed.
- Modify an approved business Spec without user authorization.

### 2.3 Execution Model

An existing Coding Agent executes the Workflow.

One Agent plays different work roles in different Stages. It does not create a separate Agent for each role.

For example:

| Stage | Agent Role |
|---|---|
| Requirement Understanding | Requirement Analyst |
| Code Planning | Solution Planner |
| Feature Specification | Spec Writer |
| Ticket Decomposition | Task Planner |
| Final Review | Plan Reviewer |

A Role is a work responsibility. It does not represent a separate Agent instance.

---

## 3. Workflow Orchestration Modes

The system provides two independent Workflow orchestration modes.

After the user starts a Workflow, the user actively chooses the execution mode.

Both modes share the same Stages, Skills, Rules, and Artifact Schema, but their execution strategies differ.

### 3.1 Strict Workflow

Suitable for:

- Complex business features.
- Major system refactoring.
- Multi-person collaborative projects.
- Development tasks that require explicit review and traceability.

Characteristics:

- Executes according to predefined stages.
- The Agent is not allowed to skip stages at will.
- Each stage has clear inputs and outputs.
- Each stage has Exit Criteria.
- The user must review each stage after it completes.
- The current stage must pass its Gate before the next stage can begin.

Flow:

```text
Requirement
    ↓
[Requirement Understanding]
    ↓
[Human Approval]
    ↓
[Code Planning]
    ↓
[Human Approval]
    ↓
[Feature Specification]
    ↓
[Human Approval]
    ↓
[Ticket Decomposition]
    ↓
[Human Approval]
    ↓
[Final Consistency Check]
    ↓
Development Ready
```

### 3.2 Adaptive Workflow

Suitable for:

- Daily development requests.
- Small features.
- Simple bug fixes.
- Tasks with clear requirements and a small scope.

Characteristics:

- Adjusts the execution stages to the task's complexity.
- Allows unnecessary stages to be merged.
- Allows stages to be skipped when they have explicit skip conditions.
- Can run multiple stages in a row.
- Key business decisions still require user confirmation.
- The final artifacts still follow the unified Artifact Schema.

For example:

```text
Simple requirement
    ↓
Requirement Understanding
    ↓
Code Planning
    ↓
Ticket
    ↓
Development Ready
```

Complex requirements can still run the full process.

Important constraint:

Adaptive does not mean the Agent can improvise freely.

Stage merging and skipping must have explicit conditions, and they must not break artifact completeness, requirement traceability, or key review requirements.

---

## 4. User Experience

### 4.1 Entry Point

The user opens the Coding Agent in the project directory.

Start the SEK Workflow:

```text
/sek-task-definition
```

### 4.2 Select Workflow Mode

The Agent first shows the two modes:

```text
Choose Workflow Mode:

1. Strict Workflow
   Full process with stage-by-stage approval.

2. Adaptive Workflow
   Flexible process based on task complexity.
```

The user chooses one of them.

### 4.3 Input Requirement

Two input methods are supported:

**Option A: Natural Language**

The user describes the requirement directly.

The Agent understands the requirement through dialogue and asks the user about key ambiguities.

**Option B: Existing PRD / Markdown**

The user provides an existing document.

The Agent reads the document and extracts:

- Business Goals
- Functional Requirements
- Business Rules
- Constraints
- Acceptance Criteria
- Open Questions
- Ambiguities
- Potential Conflicts

Information the existing document already makes clear is not asked about again.

### 4.4 Workflow Execution

Each mode enters its corresponding execution strategy.

The Agent executes tasks by Stage and saves the result of each stage to the Planning Workspace.

The user can interrupt the Workflow, then restart it later and continue the previous work.

### 4.5 Final Result

The final output is:

```text
Planning Workspace
│
├── requirement.md
├── code-plan.md
│
└── features/
    ├── F001-user-auth/
    │   ├── spec.md
    │   └── tickets/
    │       ├── T001-create-user.md
    │       └── T002-user-login.md
    │
    └── F002-user-profile/
        ├── spec.md
        └── tickets/
            └── T003-update-profile.md
```

After it passes the final consistency check, it enters:

```text
Development Ready
```

Later, a separate Coding Workflow can execute the development tasks.

---

## 5. Core Workflow Stages

### Stage 1: Requirement Understanding

**Role:** Requirement Analyst

Goal: understand the problem the user actually wants to solve.

Work content:

- Read the user input.
- Analyze business goals.
- Extract functional requirements.
- Identify business rules.
- Identify constraints and boundaries.
- Identify ambiguities and conflicts.
- Ask the user questions when necessary.

Output:

`requirement.md`

Exit Criteria:

- The core goal is clear.
- Important requirements have been extracted.
- Key ambiguities have been resolved or explicitly recorded.
- No unconfirmed business assumption is treated as fact.

### Stage 2: Code Planning

**Role:** Solution Planner

Goal: form the overall development plan.

Work content:

- Read the project structure.
- Analyze the existing tech stack.
- Read the relevant SEK Engineering Rules.
- Analyze the existing architecture and constraints.
- Identify the Features to implement.
- Analyze relationships and dependencies between Features.
- Determine the suggested implementation order.

Output:

`code-plan.md`

Exit Criteria:

- The development goal is clear.
- The Feature breakdown is reasonable.
- The technical direction is clear.
- Dependencies between Features are clear.
- There is no plan that conflicts with confirmed requirements.

### Stage 3: Feature Specification

**Role:** Spec Writer

Goal: define each Feature as an independent, verifiable functional specification.

Basic principle:

**One Feature = One Spec**

Each Feature must have its own Spec.

A Spec includes at least:

- Feature Goal
- Scope
- Out of Scope
- User Stories
- Functional Requirements
- Business Rules
- Data / API Requirements (when applicable)
- Error Handling
- Acceptance Criteria
- Dependencies
- Technical Constraints
- Open Questions

Output:

```text
features/
    F001-xxx/
        spec.md
    F002-xxx/
        spec.md
```

Exit Criteria:

- The Feature goal is clear.
- The functional behavior is clear.
- The business rules are clear.
- The acceptance criteria are verifiable.
- No critical conflict remains unresolved.

### Stage 4: Ticket Decomposition

**Role:** Task Planner

Goal: split each Feature Spec into development tasks that can be executed independently.

Basic principle:

**One Spec = N Tickets**

A Ticket is not a simple TODO. It is a unit of development work with a clear scope and acceptance criteria.

A Ticket includes at least:

- Ticket ID
- Parent Feature
- Objective
- Context
- Scope
- Out of Scope
- Requirements
- Dependencies
- Implementation Guidance
- Acceptance Criteria
- Completion Criteria

TDD can serve as the implementation strategy for a Ticket.

Depending on the nature of the task, the Agent can propose:

```text
RED
    ↓
GREEN
    ↓
REFACTOR
```

However, not every Ticket is required to follow the exact same TDD process.

Output:

```text
features/
    F001-xxx/
        spec.md
        tickets/
            T001-xxx.md
            T002-xxx.md
```

Exit Criteria:

- Every important requirement in the Spec has a corresponding Ticket or an explicit way of handling it.
- The scope of each Ticket is clear.
- Ticket acceptance criteria match the Spec.
- Ticket dependencies are complete.
- There are no circular dependencies.
- A later Coding Agent can understand and execute each Ticket.

### Stage 5: Consistency Check

**Role:** Plan Reviewer

Goal: check whether the entire Planning Workspace is consistent.

Relationships to check:

```text
Requirement
     ↓
Code Plan
     ↓
Feature Specs
     ↓
Tickets
```

Key checks:

1. Whether the Requirement is fully covered.
2. Whether the Code Plan introduces business requirements that were not confirmed.
3. Whether the Features cover the functional scope in the Code Plan.
4. Whether each Spec accurately describes its Feature.
5. Whether the Tickets cover the important Spec requirements.
6. Whether any Ticket goes beyond the scope defined by its Spec.
7. Whether the dependencies are complete.
8. Whether there are circular dependencies.
9. Whether there are unresolved key issues.
10. Whether the acceptance criteria are consistent across documents.

Output:

- Consistency Report
- Issues
- Suggested Fixes

The user makes the final review and approval.

---

## 6. Human Approval and Gates

### Strict Mode

The user must confirm after each major stage completes.

| Stage | Approval |
|---|---|
| Requirement Understanding | Required |
| Code Planning | Required |
| Feature Specification | Required |
| Ticket Decomposition | Required |
| Final Review | Required |

The next stage is not allowed to begin until the Gate passes.

### Adaptive Mode

Multiple stages can run in a row.

However, the user must be asked to confirm in these cases:

- The requirement has important ambiguities.
- The Agent needs to make a decision that affects business behavior.
- An approved requirement needs to change.
- An important technical constraint makes the original plan infeasible.
- The Feature scope needs to change.
- Final Development Ready approval.

---

## 7. Change Management

The Agent must not silently modify an approved Spec.

If the following is found later:

- A new business requirement.
- A missing original requirement.
- An infeasible technical approach.
- The Feature boundary needs adjustment.
- The acceptance criteria need to change.

The Agent must submit a Change Proposal.

A Change Proposal states at least:

1. The reason for the change.
2. The content of the change.
3. The affected Features.
4. The affected Specs.
5. The affected Tickets.
6. Whether the dependencies change.
7. Whether re-review is needed.

Approved artifacts can be updated only after the user confirms.

Features and Tickets that are not affected do not need to be fully re-executed.

---

## 8. Planning Workspace

The Planning Workspace stores the Workflow's execution state and documents.

Initial directory design:

```text
.sek/
    planning/
        requirement.md
        code-plan.md

        features/
            F001-xxx/
                spec.md
                tickets/
                    T001-xxx.md
                    T002-xxx.md

            F002-xxx/
                spec.md
                tickets/
                    T003-xxx.md

        reports/
            consistency-report.md

        metadata/
            workflow.yaml
            dependencies.yaml
```

Notes:

- `requirement.md`: the original requirement and confirmation records.
- `code-plan.md`: the overall development plan.
- `features/`: Feature Specs and Tickets.
- `reports/`: stage checks and the consistency report.
- `metadata/`: Workflow state and dependencies.

The exact directory and metadata formats are decided in the later technical design stage.

### Workflow Persistence

It must support:

- Recovery after interruption.
- Viewing the current execution stage.
- Viewing completed stages.
- Viewing content awaiting review.
- Continuing unfinished stages.
- After a Feature is modified, re-checking only the affected content.

---

## 9. Integration with SEK Engineering Knowledge

The Task Definition Workflow should use SEK's existing Engineering Knowledge.

It mainly includes:

```text
SEK
│
├── team/
│   ├── git.md
│   └── engineering.md
│
├── tech/
│   ├── go/
│   ├── rust/
│   └── flutter/
│
├── skills/
│   └── task-definition/
│
└── metrics/
```

When the Workflow runs:

1. Read the Engineering Rules the project currently uses.
2. Read the relevant tech stack rules.
3. Analyze technical constraints based on the project context.
4. Use this information in the Code Plan and Implementation Guidance.
5. In the consistency check stage, verify whether the plan violates engineering standards.

Important boundary:

**Engineering Rules constrain how the implementation is done. They must not change the user's business requirements on their own.**

If a business requirement conflicts with an engineering rule, the Agent must report it explicitly.

---

## 10. Architecture Concept

The current design uses Workflow Orchestration, not a Multi-Agent System.

Conceptual structure:

```text
                  User
                   │
                   ▼
          Coding Agent (Codex)
                   │
                   ▼
          SEK Workflow Entry
                   │
                   ▼
          Workflow Mode Selector
             /           \
            /             \
           ▼               ▼
    Strict Workflow   Adaptive Workflow
           \               /
            \             /
             ▼           ▼
              Stage Engine
                   │
       ┌───────────┼───────────┐
       │           │           │
       ▼           ▼           ▼
    Skills       Rules     Artifact Schema
       │           │           │
       └───────────┼───────────┘
                   │
                   ▼
             Coding Agent
                   │
                   ▼
           Planning Workspace
                   │
                   ▼
           Consistency Check
                   │
                   ▼
          Human Approval
                   │
                   ▼
          Development Ready
```

The Stage Engine here is the execution and orchestration logic of the Workflow. It does not mean we are building a new LLM Agent.

The actual execution, understanding, analysis, and document generation are still done by the existing Coding Agent.

---

## 11. MVP Scope

The first version prioritizes the Task Definition Workflow.

### Must Have

- Support starting with `/sek-task-definition`.
- Support both Strict and Adaptive modes.
- Support natural language input.
- Support Markdown / PRD input.
- Support requirement understanding and clarification.
- Support Code Plan generation.
- Support Feature Spec generation.
- Support Ticket decomposition.
- Support dependency analysis.
- Support consistency checks.
- Support Human Approval.
- Support Planning Workspace persistence and recovery.

### Not in MVP

- Implementing our own Agent Runtime.
- Communication between multiple independent Agent instances.
- Automatically executing all development Tickets.
- Automatically committing code and creating PRs.
- A complete team task management platform.
- A complex visual Workflow editor.

---

## 12. Current Design Decisions

| Topic | Decision |
|---|---|
| Product Type | Workflow Orchestration |
| Agent Runtime | Existing Coding Agent |
| Agent Architecture | Single Agent, Multi-Role |
| Workflow Modes | Strict + Adaptive |
| Mode Selection | User selects at startup |
| Requirement Input | Natural Language + Markdown / PRD |
| Core Structure | Requirement → Code Plan → Feature Specs → Tickets |
| Feature / Spec | One Feature = One Spec |
| Spec / Tickets | One Spec = N Tickets |
| Strict Approval | Stage-by-stage approval |
| Adaptive Approval | Key decision approval |
| Persistence | Planning Workspace |
| Final State | Development Ready |

---

## 13. Next Design Step

The next stage does not rush into discussing code implementation.

First, define the execution specification for each Stage in more detail.

Each Stage needs to specify:

1. Input: what input is needed?
2. Context: which project context and Rules need to be read?
3. Role: what responsibility does the Agent play?
4. Skill: what specific work is performed?
5. Output: what artifacts are produced?
6. Verification: how is artifact quality checked?
7. Exit Criteria: under what conditions can the next stage begin?
8. Human Gate: does the user need to approve?

The end result is a reusable set of Stage Definitions.

This set of Stage Definitions will be the common foundation for both the Strict and Adaptive Workflows.
