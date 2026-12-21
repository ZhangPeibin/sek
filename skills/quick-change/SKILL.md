---
name: quick-change
description: Lightweight execution for small, well-defined changes without formal planning artifacts.
disable-model-invocation: true
---

# Quick Change

Use this workflow for small, well-defined changes. Before editing, load and follow the project's applicable Team, Technology, and Project rules; project approval requirements take precedence over direct execution. Quick Change changes planning depth only, never engineering standards.

## Boundary

Use Quick Change when all of these hold:

- The requested behavior is already defined.
- The scope is limited and identifiable.
- Implementation needs no extensive coordination.
- The change can be verified with reasonable effort.

Typical suitable changes are a localized bug fix, a UI layout or styling adjustment, a validation condition correction, a function's behavior change, a simple field added to an existing interface, a text, configuration, or documentation update, or a small isolated improvement. Complexity and business risk matter more than file or line counts.

Do not use Quick Change, and stop if one of these appears during implementation, when the work involves:

- multiple independent features or coordinated implementation across independent tasks;
- significant cross-module changes or architectural redesign;
- new or unclear business rules, or unresolved important business decisions;
- complex data model changes or migrations;
- critical financial, payment, ledger, security, or permission logic;
- reliable implementation that requires broader architectural planning;
- work already covered by an approved Task Definition planning workspace under `.sek/planning/`.

When the boundary is exceeded or discovered mid-way:

1. Stop expanding the implementation.
2. Explain the additional complexity, affected scope, and risks.
3. Recommend the matching workflow:
   - if an approved `.sek/planning/<slug>/` workspace already covers the request, recommend `implement`;
   - otherwise recommend switching to Task Definition.
4. Preserve useful investigation findings.
5. Leave the working tree and all unfinished edits exactly as they are. Do not revert, reset, checkout, stash, or delete them.
6. Report the modified files for inspection.
7. Wait for the user's decision. Do not start Task Definition or `implement` automatically.

## Working with Implement

`implement` executes an approved Task Definition planning workspace with fresh implementer and verifier agents, task worktrees, per-ticket commits, separate progress state in `metadata/implementation.json`, and a confirmation-gated implementation report.

- Quick Change does not design or execute an approved planning workspace. If the request matches an approved workspace or one of its tickets, stop and recommend `implement`, then wait for the user's decision.
- Quick Change does not create or edit planning artifacts under `.sek/planning/`, implementation state, or implementation reports.
- If Quick Change discovers scope beyond its boundary and no approved workspace exists, recommend Task Definition to create one; if an approved workspace already exists, recommend `implement` to execute it.

## Step 1: Understand

Inspect the relevant source code, existing implementation, and existing tests. Identify the expected behavior, directly affected components, missing information, and risks. Keep exploration inside the requested scope.

Ask the user when a critical business decision is unclear. Never turn an assumption into confirmed behavior.

Done when the expected behavior is stated in one sentence, affected components are identified, and every blocking ambiguity has been put to the user.

## Step 2: Implement

Implement the requested change directly, following existing architecture and conventions. Keep the diff focused on the requested behavior and preserve existing behavior unless the request changes it.

Done when the diff contains only changes required by the request and follows the loaded rules.

## Step 3: Verify

Match verification depth to the change's risk. Select relevant checks from unit tests, integration tests, lint and static analysis, build checks, tests added or updated for the changed behavior, final diff inspection, and checks for unintended side effects. Prefer executable evidence from commands that actually ran.

Record each check with exactly one outcome:

- **passed**: the command ran and its result supports the requested behavior.
- **failed**: the check ran and did not pass. Fix the issue and verify again; do not report the change complete while it still fails.
- **not run**: the check could not be performed. Name the check and the reason; never count it as passed.

If verification cannot establish correctness, state that the change is not fully verified.

Done when every reported check has an outcome, passed checks cite executed commands and results, not-run checks name their reason, and failed checks are fixed and rerun or reported as unresolved.

## Step 4: Report

Provide a concise completion report covering what changed, why, important files or components affected, verification activities performed, test results, and known limitations or unresolved issues. Follow existing project conventions for recording changes and results; no formal planning artifacts or report are required.

Done when the report covers every item and matches the verification outcomes, with unverified work labeled as such.

## Approval

Proceed directly without stage approvals when the requested behavior is clear, scope is limited, no critical business decision is needed, and the change stays within the expected risk boundary.

Ask the user before proceeding when critical requirements are ambiguous, the change expands the original scope, a potentially breaking behavior change is necessary, or a high-impact decision cannot be inferred safely.
