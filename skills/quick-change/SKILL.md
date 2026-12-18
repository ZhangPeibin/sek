---
name: quick-change
description: Lightweight execution path for small, well-defined changes. Understand the request, implement it directly, verify with risk-matched evidence, and report the result without formal planning artifacts; escalate to Task Definition when scope or risk exceeds the boundary.
disable-model-invocation: true
---

# Quick Change Workflow

Use this workflow for small, well-defined changes that do not need formal planning artifacts. Load and follow the project's applicable Engineering Knowledge before editing: Team Rules, Technology Rules, and Project Rules. Quick Change changes planning depth only; it never weakens engineering standards.

## When to Use Quick Change

Use Quick Change only when all of these hold:

- The requested change is clearly understood.
- The scope is limited and identifiable.
- The implementation does not require extensive coordination.
- The business behavior is already defined.
- The change can be verified with a reasonable amount of effort.

Typical suitable changes:

- Fix a localized bug.
- Adjust UI layout or styling.
- Correct a validation condition.
- Modify a function's behavior.
- Add a simple field to an existing interface.
- Update text, configuration, or documentation.
- Make a small, isolated improvement.

Do not use Quick Change when the task involves:

- Multiple independent features.
- Significant cross-module changes.
- New or unclear business rules.
- Architectural redesign.
- Complex data model changes or migrations.
- Changes to critical financial, payment, ledger, security, or permission logic.
- Work that requires coordinated implementation across multiple independent tasks.

Task complexity and business risk matter more than the number of files or lines changed.

## Engineering Knowledge

Apply the same hierarchy as every other SEK workflow:

- Team Rules
- Technology Rules
- Project Rules

Read the applicable rules before changing code. Do not create an alternative set of coding standards. User approval requirements defined by project rules always take precedence over this workflow's direct-execution policy.

## Step 1: Understand

Understand the requested change before modifying code.

Responsibilities:

- Identify the expected behavior.
- Inspect the relevant source code.
- Understand the existing implementation.
- Identify directly affected components.
- Check existing tests and project constraints.
- Identify missing information or potential risks.

Rules:

- Do not assume unconfirmed business requirements.
- Ask the user when a critical decision is unclear.
- Avoid unnecessary exploration outside the requested scope.

Output: a sufficient understanding of the requested change. Do not write a formal Requirement Brief.

## Step 2: Implement

Implement the requested change directly.

Responsibilities:

- Follow the applicable Engineering Knowledge rules.
- Keep changes focused and minimal.
- Preserve existing behavior unless explicitly requested otherwise.
- Avoid unrelated refactoring.
- Follow existing architecture and coding conventions.

Rules:

- Do not introduce unrelated changes.
- Do not silently expand the scope.
- Do not weaken existing tests or validation to make the change pass.
- Do not introduce unconfirmed business behavior.

Output: the implementation and associated code changes.

## Step 3: Verify

Verify that the implementation satisfies the requested behavior. Match verification depth to the change's risk and select the relevant activities:

- Run relevant unit tests.
- Run integration tests when applicable.
- Run lint and static analysis.
- Run relevant build checks.
- Add or update tests for changed behavior.
- Inspect the final diff.
- Check for unintended side effects.

Rules:

- Prefer executable evidence over self-assessment.
- Do not claim tests passed if they were not executed.
- Report checks that could not be performed, with the reason.
- If verification fails, fix the issue and verify again.

Output: verification results and supporting evidence.

## Step 4: Report

Provide a concise completion report to the user. Include:

- What changed.
- Why it changed.
- Important files or components affected.
- Verification activities performed.
- Test results.
- Known limitations or unresolved issues.

Do not write a formal planning report.

## Escalate to Task Definition

Quick Change must not force a task to remain small when implementation reveals additional complexity. Escalate when any of these appears:

- The actual scope is significantly larger than expected.
- Multiple independent features are discovered.
- Cross-module dependencies require coordinated planning.
- Important business decisions remain unresolved.
- The change affects critical system behavior.
- A reliable implementation requires broader architectural planning.

When escalating:

1. Stop expanding the implementation.
2. Explain what additional complexity was discovered.
3. Identify the affected scope and risks.
4. Recommend switching to Task Definition.
5. Preserve useful investigation findings.
6. Wait for the user's decision. Do not start Task Definition automatically.
7. Leave existing unfinished edits untouched and report them for inspection.

Do not silently convert a small change into a large implementation.

## Artifacts

Quick Change requires no formal planning artifacts.

| Artifact | Required |
|---|---|
| Requirement Brief | No |
| Code Plan | No |
| Feature Spec | No |
| Development Tickets | No |
| Consistency Report | No |
| Requested change | Yes |
| Verification Evidence | Yes |
| Completion Report | Yes |

The requested change may be code, text, configuration, or documentation. Absence of formal planning documents does not mean absence of verification evidence. Existing project conventions for recording changes and test results still apply.

## Approval Policy

Quick Change does not require stage-by-stage approval.

Proceed directly when:

- The requested behavior is clear.
- The scope is limited.
- No critical business decision is required.
- The change is within the expected risk boundary.

Ask the user for clarification or approval when:

- Critical requirements are ambiguous.
- The proposed change expands the original scope.
- A potentially breaking behavior change is necessary.
- A high-impact decision cannot be inferred safely.

User approval requirements defined by project rules always take precedence.

## Core Principles

1. **No Unnecessary Planning**: Do not create formal planning artifacts for simple changes.
2. **Understand Before Editing**: Inspect the relevant implementation before making changes.
3. **Minimal Changes**: Modify only what is necessary.
4. **No Invented Requirements**: Never turn assumptions into confirmed business behavior.
5. **Verification Is Mandatory**: Every completed change requires appropriate verification.
6. **Evidence Before Completion**: Completion claims must be supported by actual results.
7. **Escalate When Necessary**: Complex or high-risk work must move to Task Definition.
8. **Preserve Existing Rules**: Lightweight execution does not weaken engineering standards.

## Definition of Done

A Quick Change task is complete only when:

- The requested change has been implemented.
- The implementation remains within the agreed scope.
- Applicable verification activities have been performed.
- Verification results are accurately reported.
- Known limitations and unresolved issues are disclosed.

If verification cannot establish correctness, do not report the task as fully verified.

## Relationship with Task Definition

Quick Change and Task Definition are complementary workflows that share the same Engineering Knowledge and engineering standards. The workflow choice determines how much planning is necessary, not how much quality is expected. Quick Change optimizes execution overhead; Task Definition optimizes planning, coordination, and traceability.
