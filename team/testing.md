# Testing Guidelines

## Purpose

Define the minimum testing expectations for code changes across all projects and technology stacks.

## Scope

Applies to changes that modify executable code in Go, Flutter, React, and future technology projects.

Documentation-only and repository-rule-only changes do not require a code test suite, unless the project defines a separate documentation check.

## Principles

- Tests verify behavior, not merely that code executed.
- Relevant tests should run before a change is submitted.
- A bug fix should prevent the same defect from recurring.
- Failures must not be hidden to obtain a passing result.

## Rules

1. Developers and Coding Agents MUST run the relevant tests after modifying executable code.
2. Select tests from narrowest to broadest:
   - the test that directly covers the changed behavior;
   - related unit or integration tests;
   - the project's standard test command when a narrower test cannot establish confidence.
3. If tests cannot be executed, report the exact reason and identify the checks that were not run.
4. Tests SHOULD cover normal behavior, failure cases, and important boundary conditions.
5. A bug fix SHOULD add a regression test that fails on the old behavior and passes on the fixed behavior. If a regression test cannot reasonably be added, explain why.
6. Tests MUST verify observable behavior. Do not assert only that a mock was called unless that call is the requirement.
7. Developers and Coding Agents MUST NOT delete, skip, weaken, or exclude tests solely to obtain a passing result. Changes to test expectations MUST be justified by an intentional change in expected behavior.
8. Existing unrelated failures MUST be reported separately from failures caused by the change.
9. Developers and Coding Agents MUST report the checks executed, their pass or fail status, and any checks that were not run.
10. Do not claim that tests passed unless they were actually executed.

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
