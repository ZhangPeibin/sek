# Go Rules

Rules for Go projects. They assume the [team rules](../team/README.md) already apply.

## Files

| File | Covers |
|---|---|
| [architecture.md](architecture.md) | Package layout, layering, handler/service/repository roles, dependency direction |
| [error-handling.md](error-handling.md) | Wrapping, `errors.Is`/`As`, business versus system errors, context |
| [testing.md](testing.md) | Table tests, mocks, coverage, regression tests, concurrent tests |

## Minimum expectations

- Code builds with `go build ./...` and passes `go vet ./...`.
- Tests run with `go test ./...`.
- Errors are handled, not dropped.
- Interfaces are defined by the consumer, not the implementer.

If a rule needs a project exception, record the exception in the project repository.
