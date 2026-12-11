# Task Definition Workflow - Source Requirement

**Received:** 2026-12-10
**Document:** SEK Task Definition Workflow PRD v0.1 (Draft)
**Note:** Stored as supplied, without edits. The analysis of this input lives in `discussion.md` in this directory.

---

# SEK Task Definition Workflow
## Product Requirements Document (PRD)

**Version:** v0.1
**Status:** Draft
**Product:** Shared Engineering Knowledge (SEK)
**Module:** Task Definition Workflow

---

# 1. Overview

## 1.1 Product Background

When AI Coding Agents take part in software development, users usually describe their requirements in natural language, PRDs, Markdown, or Issues.

But these inputs often cannot serve directly as reliable development tasks:

- User requirements may be incomplete or ambiguous.
- A PRD usually describes business goals but lacks technical boundaries and implementation details.
- A large requirement may contain several independent Features.
- A Feature must be further split into executable development tasks.
- Tasks have dependencies and an execution order.
- Development tasks lack clear acceptance criteria, which easily makes the Agent drift away from the original requirement.

If the raw requirement goes straight to a Coding Agent, the Agent may start coding without fully understanding the requirement.

Therefore, SEK needs to provide a Task Definition Workflow.

Through collaboration between the Agent and the user, it turns the raw requirement into a structured, executable, and verifiable development plan.

## 1.2 Product Vision

Turn any form of software development requirement into a structured Code Plan.

Core flow:

```text
Requirement
     |
     v
Requirement Understanding
     |
     v
Requirement Clarification
     |
     v
Code Plan
     |
     v
Feature Decomposition
     |
     v
Feature Specification
     |
     v
Ticket Decomposition
     |
     v
Development Ready
```

Core hierarchy:

```text
Project
  |
  +-- Code Plan
        |
        +-- Feature 001
        |      |
        |      +-- spec.md
        |      |
        |      +-- Tickets
        |             +-- T001
        |             +-- T002
        |             +-- T003
        |
        +-- Feature 002
               |
               +-- spec.md
               |
               +-- Tickets
                      +-- T004
                      +-- T005
```

Core principles:

- One Feature = One Spec
- One Spec = N Tickets
- Tickets should be independently executable where practical.
- Tickets may follow TDD-oriented development workflows.
- Feature Spec is the source of truth for feature behavior.
- Tickets must be consistent with their parent Spec.

---

# 2. Goals

## 2.1 Primary Goals

### G1. Support Multiple Requirement Inputs

Support two main input methods:

1. The user states the requirement in natural language.
2. The user provides an existing PRD, Markdown, or other requirement document.

Both inputs finally enter the same Task Definition Workflow.

### G2. Requirement Clarification

When a requirement is incomplete or ambiguous, the Agent should actively communicate with the user.

Ask questions to clarify:

- Business goals
- User roles
- Core business flows
- Feature boundaries
- Exception cases
- Business constraints
- Acceptance criteria

The Agent must not generate the final development plan while key requirements are still unclear.

### G3. Feature Decomposition

Split the complete requirement into multiple independent Features.

Each Feature should have:

- A clear business goal
- A clear feature boundary
- An independent Spec
- Definable acceptance criteria
- A reasonable split of development tasks

A simple requirement may contain only one Feature.

### G4. Ticket Decomposition

Split the Feature Spec into N development Tickets.

Each Ticket should:

- Have a clear development goal
- Have a clear Scope
- Have clear inputs and outputs
- Have executable completion criteria
- Be linked to the corresponding Spec requirements
- Identify its prerequisite dependencies

### G5. TDD-oriented Development

Support organizing Tickets according to the TDD approach.

The Agent can generate a test strategy from the Spec and Tickets, and suggest a sensible RED, GREEN, REFACTOR execution process.

Not every Ticket must map to a separate TDD phase.

### G6. Human Review and Approval

The user can review:

- Requirement
- Code Plan
- Feature Spec
- Tickets
- Ticket Dependencies

Requirements and plans that have not been confirmed must not be treated as the final approved development plan.

---

# 3. Non-goals

This stage does not cover:

1. The actual code implementation by the Coding Agent.
2. Automatic creation of Pull Requests.
3. Automatic execution of CI/CD.
4. Automatic deployment.
5. A complete Code Review system.
6. Benchmark and Rule Quality Evaluation.
7. Multi-Agent parallel execution and complex scheduling.
8. A project management platform or a full Issue Tracker.
9. Automatic modification of an approved Feature Spec.
10. Replacing Jira, Linear, GitHub Issues, or other project management tools.

The current scope only solves:

**Requirement → Code Plan → Feature Spec → Tickets**

---

# 4. User Scenarios

## 4.1 Scenario A: Natural Language Requirement

The user opens a Coding Agent and makes a simple request:

> I want to add a user registration feature to the system, supporting email registration.

### Step 1: Requirement Understanding

The Agent understands the requirement and identifies the information it already knows:

```yaml
goal: Implement user registration
registration_method:
  - email
status: needs_clarification
```

### Step 2: Requirement Clarification

The Agent finds that the requirement lacks key business definitions and actively asks the user:

- Is an email verification code needed?
- Are duplicate emails allowed?
- What are the password security requirements?
- Should the user be logged in automatically after successful registration?

The user answers step by step.

The Agent should keep the information already confirmed and avoid asking the same questions repeatedly.

### Step 3: Requirement Confirmation

The Agent organizes the requirement:

```markdown
# User Registration

## Goal
Implement email-based user registration.

## Confirmed Requirements
- Users can register with email.
- Duplicate email addresses are not allowed.
- Passwords must be securely hashed.
- Email verification is required.

## Out of Scope
- Social login.
- Phone number registration.

## Open Questions
None.
```

The user confirms the requirement.

### Step 4: Generate Code Plan

The Agent generates a Code Plan from the requirement and the project context.

### Step 5: Feature Decomposition

Split the requirement into multiple Features.

### Step 6: Generate Feature Specs

Generate one independent Spec for each Feature.

### Step 7: Generate Tickets

Split Tickets from each Spec and determine their dependencies.

### Step 8: Review

The user reviews the final plan.

After approval, the plan enters the Development Ready state.

---

## 4.2 Scenario B: Existing PRD / Markdown Input

The user provides:

```text
user-registration-prd.md
```

The Agent reads the document and performs the following:

1. Parse the document structure.
2. Extract the business goals.
3. Extract the functional requirements.
4. Extract the business rules.
5. Extract the constraints and non-functional requirements.
6. Identify requirement conflicts.
7. Identify missing information.
8. Communicate unclear points with the user.

The Agent must not assume that everything in the PRD is complete or correct.

If the document contains clear and complete requirements, the Agent can proceed directly to Code Plan generation.

If there are key ambiguities, the Agent should confirm them with the user first.

The final output is exactly the same as in Scenario A.

---

# 5. Core Concepts

## 5.1 Requirement

Requirement is the original input of the whole flow.

Sources include:

- Natural Language
- PRD
- Markdown
- GitHub Issue
- Bug Report
- Existing Project Documentation

Requirement keeps the original information and must not be overwritten by the generated plan.

## 5.2 Code Plan

Code Plan is the overall development plan for the whole requirement.

It is responsible for describing:

- Project background
- Requirement goals
- Overall technical direction
- Feature list
- Dependencies between Features
- Implementation order
- Global constraints
- Unresolved issues

The Code Plan should not carry all specific implementation details.

Specific behavior is described by the Feature Spec.

## 5.3 Feature

A Feature is a functional unit with independent business value.

For example:

```text
User Registration
  |
  +-- F001: Registration API
  |
  +-- F002: Email Verification
  |
  +-- F003: Registration Security
  |
  +-- F004: Registration Notifications
```

Feature boundaries should be based mainly on business capability and functional scope.

Do not split mechanically by code files, database tables, or technical components.

A Feature can contain multiple Tickets.

A simple requirement can also have only one Feature.

## 5.4 Feature Spec

Each Feature must have exactly one main Spec.

The Spec defines the behavior and constraints the Feature should have.

Recommended contents:

```markdown
# Feature Specification

## 1. Overview
Feature description and purpose.

## 2. Goals
What this feature should achieve.

## 3. Scope
What is included.

## 4. Out of Scope
What is excluded.

## 5. User Stories
User-facing scenarios.

## 6. Functional Requirements
Detailed expected behaviors.

## 7. Business Rules
Business constraints and rules.

## 8. Data Requirements
Relevant data structures and relationships.

## 9. API / Interface Requirements
Expected interfaces, if applicable.

## 10. Error Handling
Expected error scenarios and behavior.

## 11. Acceptance Criteria
Conditions for considering the feature complete.

## 12. Dependencies
External or internal dependencies.

## 13. Technical Constraints
Relevant architecture and technology constraints.

## 14. Open Questions
Unresolved decisions.
```

The template above is a recommendation. Fields can be adjusted according to the type of Feature.

The Spec should focus on system behavior rather than prematurely fixing specific code implementation.

## 5.5 Ticket

A Ticket is a unit of development work that can be handed to a Coding Agent.

A Feature can be split into multiple Tickets.

A recommended Ticket contains:

```markdown
# Ticket T001: Email Validation

## Parent Feature
F001 - Registration API

## Objective
Implement email format validation.

## Context
Refer to the parent Feature Spec.

## Scope
- Implement email validation.
- Handle invalid email formats.
- Integrate with registration request validation.

## Out of Scope
- Email verification delivery.
- User account creation.

## Requirements
- Follow the parent Feature Spec.
- Follow project Engineering Rules.

## Dependencies
None.

## Implementation Guidance
- Use TDD where appropriate.
- Write tests before implementation.
- Keep changes within the defined scope.

## Acceptance Criteria
- Valid email is accepted.
- Invalid email is rejected.
- Existing validation behavior remains compatible.

## Completion Criteria
- Required tests pass.
- Implementation follows project rules.
- No unrelated changes.
```

A Ticket should reference the parent Feature Spec, not copy the whole Spec.

## 5.6 Ticket Dependencies

Tickets can have dependencies.

For example:

```text
T001: Email Validation
       |
       v
T002: Registration Service
       |
       v
T003: Registration API
       |
       v
T004: Integration Tests
```

Dependencies should be clearly distinguished as:

- Required dependency: must be completed first.
- Optional dependency: can be completed first, does not block the current task.

The system should be able to detect circular dependencies and unreasonable execution order.

---

# 6. Workflow Requirements

## 6.1 Workflow Overview

```text
                  User Input
                      |
             +--------+--------+
             |                 |
       Natural Language     PRD / MD
             |                 |
             +--------+--------+
                      |
                      v
           Requirement Understanding
                      |
                      v
           Requirement Clarification
                      |
                      v
            Requirement Confirmation
                      |
                      v
                 Code Plan
                      |
                      v
            Feature Decomposition
                      |
                      v
              Feature Specs
                      |
                      v
             Ticket Decomposition
                      |
                      v
             Dependency Analysis
                      |
                      v
              Consistency Check
                      |
                      v
                Human Review
                      |
                      v
              Development Ready
```

## 6.2 Requirement Understanding

The Agent should understand the original input.

Requirements:

- Identify the requirement type.
- Extract the goal and business scenarios.
- Extract the functional requirements that are already clear.
- Identify constraints and non-functional requirements.
- Identify vague information.
- Keep the original source of the requirement.

Output: Structured Requirement.

## 6.3 Requirement Clarification

The Agent should identify the information that needs a user decision.

Requirements:

- Prioritize questions that affect business behavior.
- Avoid meaningless repeated questions.
- Distinguish information that must be confirmed from information for which a reasonable default may temporarily be used.
- Record the decisions the user explicitly makes.
- Never disguise the Agent's assumptions as facts confirmed by the user.

Output: Confirmed Requirement.

## 6.4 Code Plan Generation

Generate the Code Plan from the confirmed Requirement and the project context.

The Code Plan should include:

- Overall Goal
- Project Context
- Technical Direction
- Feature List
- Feature Dependencies
- Suggested Development Order
- Global Constraints
- Open Questions

The technical direction must reflect the actual state of the current project and must not be designed in isolation from the existing architecture.

## 6.5 Feature Decomposition

Split the Code Plan into reasonable Features.

Requirements:

- Each Feature has a clear goal.
- Feature boundaries are clear.
- Features are kept as loosely coupled as possible.
- Each Feature has independent acceptance value.
- Identify dependencies between Features.
- Avoid over-splitting.
- Avoid stuffing an entire complex requirement into one huge Feature.

## 6.6 Feature Spec Generation

Generate an independent Spec for each Feature.

Requirements:

- The Spec must cover the requirements of its Feature.
- The Spec must define the expected behavior.
- The Spec must state the scope and the out-of-scope items clearly.
- The Spec must include acceptance criteria.
- The Spec should link back to the original requirement.
- The Spec must not have unresolved conflicts with the Specs of other Features.

## 6.7 Ticket Decomposition

Split Tickets from the Feature Spec.

Requirements:

- Each Ticket must be linked to a Feature.
- Each Ticket must reference its corresponding Spec.
- Each Ticket must have a clear goal and Scope.
- Each Ticket must have acceptance criteria.
- Each Ticket must define its necessary dependencies.
- A Ticket must not go beyond the scope of its Parent Spec.
- Every important Spec requirement must have a corresponding Ticket or an explicit way of handling it.

Keep each Ticket small enough that a Coding Agent can finish it within a relatively limited scope.

But do not split just for the sake of splitting.

## 6.8 TDD Planning

When splitting Tickets, the Agent can suggest a TDD execution approach.

For example:

```text
Ticket
  |
  v
Identify Expected Behavior
  |
  v
Define Test Cases
  |
  v
RED
  |
  v
GREEN
  |
  v
REFACTOR
  |
  v
Complete
```

Requirements:

- Tests should come from the expected behavior defined in the Spec.
- Prioritize covering the normal path and important exception paths.
- Do not modify correct business requirements just to make tests pass.
- Different types of Tickets can use different test strategies.
- TDD is a development method, not a fixed template that every Ticket must follow mechanically.

## 6.9 Consistency Check

Before final approval, check:

### Requirement → Code Plan

- Does it cover the original requirement?
- Does it miss any important business goal?
- Does it introduce any unconfirmed requirement?

### Code Plan → Feature Specs

- Does every Feature have a Spec?
- Does each Feature cover the functions in the Code Plan?
- Do any conflicts exist between Features?

### Feature Spec → Tickets

- Does each Ticket belong to the correct Feature?
- Does every important requirement in the Spec have a corresponding task?
- Does any Ticket go beyond the scope of the Spec?
- Are the Ticket acceptance criteria consistent with the Spec?
- Are the Ticket dependencies complete?
- Are there any circular dependencies?

The Consistency Check should give specific issues and the matching evidence, not just return a single overall score.

---

# 7. Approval and Change Management

## 7.1 Approval Points

Set up three main review points:

1. Requirement Approval
2. Code Plan / Feature Spec Approval
3. Ticket Plan Approval

For a simple requirement, the review process can be merged.

For a large requirement, approval can be done in stages.

## 7.2 Change Management

An approved Spec must not be modified silently by the Agent.

When development finds any of the following:

- The requirement is incomplete.
- Business logic conflicts.
- The original technical approach is not feasible.
- New boundary conditions.
- The original acceptance criteria are unreasonable.

the Agent should raise a Change Proposal.

A Change Proposal should explain:

- The reason for the change.
- The affected Feature.
- The affected Spec.
- The affected Tickets.
- The impact on dependencies and the development order.

Related documents may only be updated after the user confirms.

## 7.3 Versioning

Important artifacts should keep a modification history.

At minimum, the following must be traceable:

- The current Spec version.
- Whether a Ticket is based on the current Spec.
- Which Tickets need re-review because the Spec changed.
- Which requirements have been confirmed by the user.

---

# 8. Artifact Structure

Suggested project directory:

```text
project/
│
├── AGENTS.md
│
└── .sek/
    ├── manifest.json
    │
    └── planning/
        │
        └── user-registration/
            │
            ├── requirement.md
            │
            ├── code-plan.md
            │
            ├── features/
            │   │
            │   ├── F001-registration-api/
            │   │   ├── spec.md
            │   │   └── tickets/
            │   │       ├── T001-email-validation.md
            │   │       ├── T002-registration-service.md
            │   │       └── T003-registration-api.md
            │   │
            │   └── F002-email-verification/
            │       ├── spec.md
            │       └── tickets/
            │           ├── T004-verification-code.md
            │           └── T005-email-delivery.md
            │
            └── metadata/
                ├── status.yaml
                └── dependencies.yaml
```

The directory structure is a product suggestion and may be adjusted during the final technical design stage.

## Artifact Responsibilities

| Artifact | Responsibility |
|---|---|
| requirement.md | Stores the original requirement and the confirmation record |
| code-plan.md | Stores the overall development plan |
| spec.md | Defines the complete behavior of a single Feature |
| ticket.md | Defines an executable development task |
| status.yaml | Records the workflow status |
| dependencies.yaml | Records Feature / Ticket dependencies |

---

# 9. Workflow States

The task definition flow is suggested to be divided into the following states:

```text
Draft
  |
  v
Understanding
  |
  v
Clarification
  |
  v
Requirement Confirmed
  |
  v
Planning
  |
  v
Spec Generated
  |
  v
Tickets Generated
  |
  v
Review
  |
  v
Approved
  |
  v
Development Ready
```

State descriptions:

| State | Description |
|---|---|
| Draft | Raw requirement received |
| Understanding | Analyzing the requirement |
| Clarification | Waiting for the user to supply more information |
| Requirement Confirmed | Requirement confirmed |
| Planning | Generating the Code Plan |
| Spec Generated | Feature Specs generated |
| Tickets Generated | Tickets generated |
| Review | Waiting for user review |
| Approved | Approved by the user |
| Development Ready | Ready to enter development execution |

If a Spec undergoes a major change, the affected Tickets must re-enter Review.

---

# 10. Integration with SEK Engineering Knowledge

The Task Definition Workflow must not be separated from SEK's Shared Engineering Knowledge.

When organizing requirements and generating plans, the Agent should be able to use:

## Team Rules

For example:

- Engineering architecture principles.
- Naming conventions.
- Git conventions.
- Testing standards.
- Security standards.
- Code quality requirements.

## Tech Stack Rules

For example:

- Go Engineering Rules.
- Rust Engineering Rules.
- Flutter Engineering Rules.
- React Engineering Rules.

## Project Context

For example:

- The current project architecture.
- The tech stack.
- Existing modules.
- API conventions.
- Data models.
- Existing technical decisions.

This information helps the Agent generate plans that match the actual state of the project.

Important principle:

**Business requirements are defined by the user and product documents. Engineering constraints are provided by SEK Rules and the project context.**

Engineering Rules must not change the user's business requirements on their own.

When a business requirement conflicts with an engineering rule, the conflict must be reported explicitly, not resolved silently by choosing one side and hiding the conflict.

---

# 11. User Experience Requirements

## 11.1 Conversational Interaction

The whole requirement-gathering process should support natural language interaction.

The Agent should:

- Focus on the most important question at a time.
- Use expressions the user can easily understand.
- Show the information already confirmed.
- Clearly distinguish facts, assumptions, and items pending confirmation.
- Not ask unnecessary questions just to fill a template.

## 11.2 Document-based Interaction

After the user provides a PRD, the Agent should make use of the existing information first.

It should not ask the user to repeat content that is already clearly written in the document.

## 11.3 Incremental Generation

The Agent can generate artifacts in stages.

For example:

1. Generate the Code Plan first.
2. The user confirms the Feature split.
3. Then generate each Feature Spec.
4. The user reviews the Specs.
5. Finally generate the Tickets.

It is not required to generate everything at once.

## 11.4 Traceability

Important development tasks should be traceable back to:

```text
Original Requirement
       |
       v
Code Plan
       |
       v
Feature Spec
       |
       v
Ticket
       |
       v
Acceptance Criteria
```

---

# 12. Acceptance Criteria

The MVP of the Task Definition Workflow must meet the following conditions.

## AC1: Natural Language Input

- The user can state a requirement in one natural language sentence.
- The Agent can identify the goal and the unclear information.
- The Agent can communicate with the user.
- The Agent can generate a structured Requirement.

## AC2: Document Input

- The Agent can read the PRD / Markdown the user provides.
- It can extract the requirements and constraints.
- It can identify ambiguities and conflicts in the document.
- It can confirm key questions with the user.

## AC3: Code Plan

- It can generate a Code Plan.
- The Code Plan can contain a Feature list.
- It can describe Feature dependencies.
- It can record the technical direction and global constraints.

## AC4: Feature Spec

- One Feature corresponds to one Spec.
- The Spec contains the goal, scope, business rules, and acceptance criteria.
- The Spec can be traced back to the original requirement.
- The Specs of different Features must not have unresolved conflicts.

## AC5: Ticket Decomposition

- One Spec can be split into N Tickets.
- Each Ticket has a clear goal and acceptance criteria.
- Each Ticket is linked to its Parent Feature.
- The Ticket can describe its necessary dependencies.
- A Ticket must not go beyond the scope of its Parent Spec.

## AC6: TDD Support

- The Agent can propose a test strategy for suitable Tickets.
- It can identify test scenarios from the acceptance criteria.
- It can give RED / GREEN / REFACTOR suggestions.
- It does not force all Tickets to use the same TDD template.

## AC7: Consistency

- It can check the coverage between the Requirement and the Code Plan.
- It can check the consistency between the Code Plan and the Feature Specs.
- It can check the consistency between the Feature Specs and the Tickets.
- It can identify omissions, conflicts, and out-of-scope tasks.

## AC8: Human Approval

- The user can review and modify the generated results.
- Before user approval, the plan must not be marked as Development Ready.
- An approved Spec must not be modified silently by the Agent.
- When a Spec changes, the affected Tickets must be identified.

---

# 13. MVP Scope

The first phase implements only the most core Task Definition capabilities.

### Must Have

- Natural language requirement input.
- PRD / Markdown input.
- Requirement Understanding.
- Requirement Clarification.
- Code Plan Generation.
- Feature Decomposition.
- One Feature = One Spec.
- One Spec = N Tickets.
- Ticket Dependencies.
- TDD-oriented guidance.
- Basic Consistency Check.
- Human Approval.
- Markdown file artifacts.

### Should Have

- Spec version management.
- Ticket status management.
- Visualization of dependencies between Features.
- Bidirectional traceability between requirements and Tickets.
- Change Proposal.

### Not in MVP

- Web UI.
- Multi-Agent parallel execution.
- Automatic creation of external Issues.
- Automatic code development.
- Automatic PR Review.
- Automatic CI/CD.
- Benchmark.

---

# 14. Open Questions

The following items are left for later technical and product design discussion.

1. Should the Task Definition Workflow be run entirely by one Agent, or by multiple specialized Agents?
2. Does Requirement Clarification need its own Skill?
3. Should the Code Plan, Feature Spec, and Ticket each have their own Skill?
4. Does the Feature Spec template need to be adjusted dynamically according to the project's tech stack?
5. How is Ticket granularity controlled? How do we tell when a Ticket is too big or too small?
6. Are Tickets allowed to depend on Tickets in other Features?
7. Do Tickets need to support parallel execution?
8. How are the status and version of a Spec linked to those of its Tickets?
9. How does the Agent check the consistency of Specs and Tickets?
10. How do we keep the Agent from inventing business rules when the requirement is unclear?
11. How are SEK Rules, Skills, and Project Context injected into the whole Workflow?
12. How do the final artifacts connect to the subsequent Coding Workflow?

---

# 15. Final Product Definition

SEK Task Definition Workflow is an Agent-driven flow for requirement analysis and development plan generation.

It supports two inputs:

- The user states the requirement in natural language.
- The user provides an existing PRD / Markdown.

By communicating with the user, analyzing the project context, and using SEK Engineering Knowledge, it turns the requirement into:

```text
Requirement
    |
    v
Code Plan
    |
    v
N Features
    |
    +-- Feature 001
    |      |
    |      +-- spec.md
    |      |
    |      +-- N Tickets
    |
    +-- Feature 002
    |      |
    |      +-- spec.md
    |      |
    |      +-- N Tickets
    |
    +-- Feature N
           |
           +-- spec.md
           |
           +-- N Tickets
```

The end result is a structured, traceable, reviewable, and executable development plan.

**The goal of SEK is not to make the Agent start writing code faster. It is to make sure that, before the Agent starts writing code, it knows what to do, why it is doing it, how complete it must be, and how to verify that it is done.**
