---
name: code-review
description: Review a pull request for high-signal defects and rule violations. Use when the user asks for a code review, PR review, bug review, or an assessment of recent changes.
---

# Code Review

Review the pull request the user names. Report defects worth fixing, not observations. A false positive costs more than a missed nit.

## Before you start

1. Skip a closed or draft pull request and say why.
2. Read the pull request description. It states the intended behavior and the author's intent.
3. Read existing review comments. Do not repeat a finding already raised.
4. Read the instruction files that apply to the changed files: the root `AGENTS.md`, plus any `AGENTS.md` in a directory the diff touches. A file in a sibling directory does not apply.

## Method

1. Read the diff first. Open surrounding files only to confirm a finding, not to discover one.
2. Check the diff against the checklist below.
3. Confirm every candidate finding:
   - point at the diff lines and the code path that triggers it,
   - if it depends on inputs or state you cannot establish, ask a question instead,
   - for a rule violation, quote the rule and show its scope covers the changed file,
   - drop the finding if any step fails.
4. Report one finding per issue, most severe first.

## Checklist

### Correctness

- Does the code do what the PR claims?
- Are edge cases handled (empty, zero, missing, duplicate, concurrent)?
- Are boundaries correct (off-by-one, ranges, time zones, rounding)?
- Does it preserve behavior others rely on? If behavior changes, is it intentional and documented?

### Design

- Does it respect project layering? Business logic must not depend on transport, storage, or UI types.
- Is every new dependency, abstraction, or interface justified by a current need?
- Is the change in the right place? Reject duplicated helpers or parallel abstractions.
- Is there a single source of truth, or is state being copied?

### Errors

- Are all errors checked, wrapped, and handled or returned?
- Can callers distinguish error kinds and get enough context?
- Are errors swallowed, turned into empty values, or logged and ignored?

### Security

- Is input validated at the boundary?
- Is authorization enforced on the server for every protected action?
- Are secrets kept out of code, logs, and errors?
- Follow the project's security rules.

### Tests

- Is new behavior covered by a test that would fail without the change?
- Does a bug fix include a regression test?
- Do tests assert observable behavior, not just mock calls?

### Readability

- Can an agent understand intent without asking the author?
- Is the change small enough to review? If not, request a split.
- Are there dead code, debug output, commented-out blocks, or leftover TODOs?

## Do not flag

- A problem the diff did not introduce, unless it blocks this change.
- Code that looks wrong but is correct for the inputs the contract allows.
- A style preference a formatter or linter already covers.
- Missing tests, coverage, or hardening that no rule requires for this change.
- A rule the code silences with a documented, scoped ignore.
- Anything you cannot confirm.

## What blocks merge

Blocking:

- Correctness bug or behavior that contradicts the PR description
- Unhandled error path that can lose data or leave inconsistent state
- Security issue: missing authorization, unvalidated input in a query, leaked secret
- Missing regression test for a bug fix, or missing required tests for new behavior
- Build or test breakage
- A quoted rule violation whose scope covers the changed file, with no documented project exception

Not blocking alone:

- Naming preference
- Formatting or import order when a formatter exists
- Restructuring suggestions for otherwise correct code
- Personal style preferences not mandated by the project

## Comment style

- Mark comments as `blocking:`, `nit:`, or `question:`.
- Explain why. Suggest a concrete alternative when possible.
- Ask about intent before asserting a bug when unsure.
- Review the change, not the author.
- One comment per issue, not per occurrence.
- Link to code with a permalink that uses the full commit SHA and one line of context on each side.

## Posting

Post comments only when the user asks. When they do:

- Post one comment per unique issue.
- Include a committable suggestion only when committing it fixes the issue entirely.
- For larger fixes, describe the issue and the direction instead of a suggestion block.

## Self-check

- Read the PR description and the applicable `AGENTS.md` files.
- Ran the relevant tests, or reported why not.
- Every reported finding has a line reference and a confirmed trigger.
- No finding repeats an existing comment.
- No TODOs, debug code, or unrelated changes are left in the reviewed diff.
