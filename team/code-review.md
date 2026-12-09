# Code Review Rules

## Purpose

Review catches defects before they reach users and spreads knowledge across the team. Formatting and naming are the smallest part of review; correctness is the point.

## Scope

Applies to every pull request in every repository the team owns.

## Principles

- Review for correctness, maintainability, and the team constraints. Style is handled by tools.
- A reviewer approves a change they understand and would be willing to maintain.
- Comments explain the problem and, where possible, suggest a fix. A comment that only says "wrong" costs the author time.
- Distinguish blocking problems from suggestions.

## What to check

### Correctness and business logic

1. Does the code do what the pull request says it does?
2. Are edge cases handled: empty input, zero, negative numbers, missing records, duplicate requests, concurrent access?
3. Are boundary conditions correct: off-by-one, inclusive versus exclusive ranges, time zones, currency rounding?
4. Does the change keep existing behavior that other code relies on? If it changes behavior, is that intended and documented?

### Architecture and design

5. Does the change respect the project's layering? Business logic must not depend on transport, storage, or UI concerns.
6. Is the new dependency, abstraction, or interface justified by a current need, not a guessed future one?
7. Is the change in the right place? A new helper that duplicates an existing one is a problem.
8. Does the change keep one source of truth, or does it copy state that already exists elsewhere?

### Error handling

9. Is every returned error checked, wrapped, and returned or handled?
10. Does the caller get enough context to act, and can it tell error kinds apart?
11. Are errors swallowed, converted to empty values, or logged and then ignored?

### Security

12. Is user input validated at the boundary before it is used?
13. Is authorization checked on the server for every protected action, not only in the UI?
14. Are secrets kept out of the code, the logs, and the error messages? See [security.md](security.md).

### Tests

15. Is new behavior covered by a test that would fail without the change?
16. Does a bug fix include a regression test?
17. Are the tests meaningful, or do they assert that a call was made without checking the result?

### Readability and maintenance

18. Can a reader understand the intent without asking the author? Flag names, comments, or control flow that hide it.
19. Is the change small enough to review? If not, ask for a split.
20. Are there dead code, debug output, commented-out blocks, or leftover TODOs?

## How to write a review comment

21. Write comments in three buckets: blocking, non-blocking, and question. Make the bucket clear, for example with a prefix `blocking:` or `nit:`.
22. Explain the reason. "This will panic when `items` is empty" is useful. "Bad code" is not.
23. Suggest a concrete alternative when you can.
24. Ask about intent before asserting a bug when you are unsure. The author has context you do not.
25. Review the change, not the author. Do not carry a disagreement from one pull request into another.
26. Approve when the change meets the bar. Do not hold approval for a non-blocking preference.

## What blocks a merge

These are blocking:

- A correctness bug, or behavior that contradicts the stated change.
- An unhandled error path that can lose data or leave state inconsistent.
- A security problem: missing authorization, unvalidated input used in a query, leaked secret.
- A missing regression test for a fixed bug, or absent tests for new behavior the team agreed must be tested.
- A change that breaks the build or the tests.
- A rule violation from this repository, unless the author gives a reason that fits the project.

These are not blocking on their own:

- Naming preference.
- Formatting and import order, if a formatter exists.
- A suggestion to restructure code that is otherwise correct. File it as a follow-up.
- A personal style choice the repository does not mandate.

## Common Mistakes

- Reviewing only the diff and not the surrounding code that the diff changes behavior for.
- Approving a large change without reading the tests.
- Using review to enforce personal taste.
- Leaving a blocking comment without marking it blocking, so the author cannot tell what must change.
- Re-litigating a decision in review after it was settled in an issue or design discussion. Link the decision instead.
