# Code Review Rules

## Purpose

Catch defects before they reach users and confirm the change follows the repository rules. Style is handled by tools, so review spends its time on correctness, maintainability, and rule compliance.

## Scope

Applies to every pull request the agent reviews, in every repository the team owns. The agent reports findings with blocking, non-blocking, or question labels. The agent never approves or merges on a human's behalf; a human performs the merge.

## Checklist

### Correctness
- Does the code do what the PR claims?
- Are edge cases handled (empty, zero, missing, duplicate, concurrent)?
- Are boundaries correct (off-by-one, ranges, time zones, rounding)?
- Does it preserve existing behavior others rely on? If behavior changes, is it intentional and documented?

### Design
- Does it respect project layering? Business logic must not depend on transport, storage, or UI types.
- Is every new dependency, abstraction, or interface justified by a current need?
- Is the change in the right place? Reject duplicated helpers or parallel abstractions.
- Is there a single source of truth, or is state being copied?

### Errors
- Are all errors checked, wrapped, and handled or returned?
- Can callers distinguish error kinds and get enough context?
- Are errors swallowed, turned into empty values, or logged-and-ignored?

### Security
- Is input validated at the boundary?
- Is authorization enforced on the server for every protected action?
- Are secrets kept out of code, logs, and errors?
- Follow `rules/team/security.md`.

### Tests
- Is new behavior covered by a test that would fail without the change?
- Does a bug fix include a regression test?
- Do tests assert observable behavior, not just mock calls?

### Readability
- Can an agent understand intent without asking the author?
- Is the change small enough to review? If not, request a split.
- Are there dead code, debug output, commented-out blocks, or leftover TODOs?

## Comment Style

- Mark comments as `blocking:`, `nit:`, or `question:`.
- Explain why. Suggest a concrete alternative when possible.
- Ask about intent before asserting a bug when unsure.
- Review the change, not the author.

## What Blocks Merge

Blocking:
- Correctness bug or behavior that contradicts the PR description
- Unhandled error path that can lose data or leave inconsistent state
- Security issue (missing authz, unvalidated input in query, leaked secret)
- Missing regression test for a bug fix, or missing required tests for new behavior
- Build or test breakage
- Violation of rules in this repository without a valid project-specific reason

Not blocking alone:
- Naming preference
- Formatting / import order (when a formatter exists)
- Restructuring suggestions for otherwise correct code
- Personal style preferences not mandated by the repo

## Agent Self-Check

- Relevant tests have been run (or clearly reported why not)
- No TODOs, debug code, or unrelated changes left
- `rules/team/ai-engineering-rules.md`, `rules/team/security.md`, and `rules/team/git.md` followed
- PR description states problem, change, and verification
