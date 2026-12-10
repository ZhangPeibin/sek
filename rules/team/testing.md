# Testing Rules

## Purpose

Define the minimum testing expectations for code changes across all projects and technology stacks.

## Scope

Applies to changes that modify executable code in Go, Flutter, Python, React, Rust, and future technology projects.

Documentation-only and repository-rule-only changes do not require a code test suite, unless the project defines a separate documentation check.

## Principles

- Tests verify behavior, not merely that code executed.
- Relevant tests should run before a change is submitted.
- A bug fix should prevent the same defect from recurring.
- Failures must not be hidden to obtain a passing result.

## Rules

1. Run the relevant tests after changing executable code.
2. Select tests from narrowest to broadest:
   - the test that directly covers the changed behavior;
   - related unit or integration tests;
   - the project's standard test command when a narrower test cannot establish confidence.
3. If tests cannot run, report the exact reason and name the checks that were not run.
4. Cover normal behavior, failure cases, and important boundary conditions.
5. A bug fix adds a regression test that fails on the old behavior and passes on the fix. If a regression test cannot reasonably be added, say why in the pull request.
6. Test observable behavior. Do not assert only that a mock was called unless the call itself is the requirement.
7. Do not delete, skip, weaken, or exclude a test to get a passing result. A changed expectation needs an intentional behavior change behind it.
8. Report an unrelated pre-existing failure separately from a failure caused by the change.
9. Report the checks run, their result, and the checks not run.
10. Do not claim a test passed unless it ran.

Stack files give the mechanics: [`tech/go/testing.md`](../tech/go/testing.md), [`tech/flutter/testing.md`](../tech/flutter/testing.md), [`tech/python/testing.md`](../tech/python/testing.md), [`tech/react/testing.md`](../tech/react/testing.md), and [`tech/rust/testing.md`](../tech/rust/testing.md).

## Examples

Report results honestly:

```text
Unit tests: Passed
Integration tests: Not run
Reason: The database test service is unavailable.
```

Incorrect: claiming success without executing tests:

```text
All tests passed.
```

Regression test with a clear failure condition:

```text
Bug: canceling an order twice creates two refunds.
Test: cancel the same order twice and assert that exactly one refund exists.
```

Incorrect: testing the mock instead of observable behavior:

```text
Test: assert that cancelOrder was called once.
```

It proves only that the method was invoked. It does not prove that duplicate cancellation caused only one refund.
