# Go Testing Rules

## Purpose

Tests let a change be made with confidence and catch a bug again after it is fixed. A test that cannot fail, or that tests the mock rather than the code, does neither.

## Scope

Applies to all Go code. It covers unit and integration tests; it does not fix a coverage number.

## Principles

- Test behavior through the public surface, not private implementation details.
- A test must be able to fail. If you cannot describe the bug it would catch, delete it.
- Prefer real dependencies in integration tests and small fakes in unit tests.
- Every fixed bug with a chance of returning gets a regression test.

## Rules

### Structure and naming

1. Put tests in `_test.go` files next to the code.
2. Name a test `TestXxx_behavior` or `TestXxx_condition`, for example `TestCreate_rejectsBelowMinimum`. The name states the case.
3. Use `t.Run` subtests so a failing case is named in the output.
4. Use `t.Helper()` in shared assertion helpers so failures point at the caller.

### Table-driven tests

5. Use a table for the same behavior with several inputs.
6. Give each case a `name` field and run it with `t.Run(tt.name, ...)`.
7. Include the interesting cases: empty, zero, negative, boundary, and one representative valid case.
8. Keep the assertion in the loop, not copied per case.

```go
func TestParseAmount(t *testing.T) {
    tests := []struct {
        name    string
        input   string
        want    int64
        wantErr error
    }{
        {"zero", "0", 0, nil},
        {"negative", "-1", 0, ErrNegative},
        {"empty", "", 0, ErrInvalid},
        {"valid", "1250", 1250, nil},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            got, err := ParseAmount(tt.input)
            if !errors.Is(err, tt.wantErr) {
                t.Fatalf("err = %v, want %v", err, tt.wantErr)
            }
            if got != tt.want {
                t.Fatalf("got %d, want %d", got, tt.want)
            }
        })
    }
}
```

### Unit versus integration

9. A unit test exercises one function or one service with its dependencies replaced.
10. An integration test exercises the real database, queue, or HTTP boundary. Mark it so it can run separately, for example with a build tag or an environment guard.
11. Do not put a test that needs Docker in the default `go test ./...` path unless the project already requires it.

### Mocks and fakes

12. Prefer a hand-written fake that implements a small interface over a generated mock when the interface is simple.
13. Test the real behavior. Do not assert that a mock method was called unless the call itself is the requirement, such as "the email is sent exactly once".
14. A fake must match the real contract, including the errors it returns. Otherwise the test proves nothing.
15. Do not mock the type under test.

### Coverage

16. Use coverage to find untested code paths, not as a pass/fail gate on its own.
17. A project may set a coverage floor. It must not reward tests that only call code without asserting results.
18. Critical paths (money, auth, data loss) need direct tests, whatever the overall percentage.

### Regression tests

19. When fixing a bug that could return, add a test that fails on the old code and passes on the new code.
20. Name it after the bug or the behavior, for example `TestCancel_doesNotChargeTwice`.
21. Reference the issue number in a comment when the project uses issue tracking.

### Concurrency

22. Run concurrency tests with `go test -race`.
23. Test that a goroutine finishes and that no work is lost when a context is canceled.
24. Do not use `time.Sleep` to wait for a goroutine. Use a channel, `sync.WaitGroup`, or a condition the test can observe.
25. Keep concurrency tests fast and deterministic. A flaky test is worse than no test.

## Common Mistakes

- A test with no assertion, or one that only checks `err != nil` when the value matters too.
- Asserting on an error message string instead of an error kind.
- A table test where every case is the same shape and added only to raise coverage.
- Mocking everything, so the test passes while the real integration breaks.
- `time.Sleep` in place of synchronization.
- Deleting a flaky test instead of making it deterministic.
- A bug fix with no regression test.
