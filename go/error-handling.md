# Go Error Handling Rules

## Purpose

Go returns errors as values. A program that ignores them fails later, in a place far from the cause, with a message that names none of the cause. These rules keep error information from being lost on the way up.

## Scope

Applies to all Go code in services, libraries, and CLIs.

## Principles

- An error is part of the function contract, so handle it or return it.
- Wrap to add context, not to hide the cause.
- Callers distinguish error kinds with `errors.Is` and `errors.As`, not with string matching.
- Log an error once, at the boundary that decides what to do with it.

## Rules

### Handling

1. Never discard an error silently. `_ = doThing()` is allowed only when the operation cannot fail in a way the caller can act on, and the reason is written in a comment.
2. If a function returns an error, the caller must check it. Returning it upward or handling it are both acceptable; ignoring it is not.
3. Do not log and return the same error unless the caller cannot see logs and really needs both. Duplicate logging produces the same failure several times.
4. Handle an error where you can act on it. Return it where you cannot.

### Wrapping

5. Wrap an error with `%w` to add context and preserve the cause: `fmt.Errorf("load order %s: %w", id, err)`.
6. Use `%v` only when you deliberately want to break the chain. That is rare; prefer `%w`.
7. Put context in the wrapper, not repeated in every layer. `load order: read row: connection refused` is enough; do not prefix every layer with the service name.
8. Do not wrap with a new sentinel that loses the original. If callers must detect the original, keep the `%w` chain.

### Classifying errors

9. Define sentinel errors for conditions a caller must react to: `var ErrNotFound = errors.New("not found")`.
10. Define a typed error when the caller needs data from the error, such as a field name or a retry delay.
11. Check with `errors.Is(err, ErrNotFound)` and `errors.As(err, &target)`. Do not compare error strings or use `==` on wrapped errors.
12. Separate business errors from system errors. A business error (validation, conflict, forbidden) is expected and maps to a specific response. A system error (database down, network failure) is unexpected and maps to a generic failure.

### Consumer-side handling

13. A transport layer maps business errors to status codes and system errors to a generic failure, and logs system errors.
14. Do not leak internal error text to an external caller. Log the detail; return a stable message.

### Context and cancellation

15. Return `ctx.Err()` behavior consistently. When a context is canceled, propagate the error rather than replacing it with a new one.
16. Do not wrap a cancellation error in a way that hides `context.Canceled` or `context.DeadlineExceeded` from `errors.Is`.

## Examples

Correct wrapping and checking:

```go
func (s *Service) Get(ctx context.Context, id string) (*Order, error) {
    o, err := s.store.Find(ctx, id)
    if err != nil {
        if errors.Is(err, sql.ErrNoRows) {
            return nil, fmt.Errorf("order %s: %w", id, ErrNotFound)
        }
        return nil, fmt.Errorf("find order %s: %w", id, err)
    }
    return o, nil
}
```

Caller distinguishes kinds:

```go
o, err := svc.Get(ctx, id)
switch {
case errors.Is(err, ErrNotFound):
    http.Error(w, "order not found", http.StatusNotFound)
case err != nil:
    log.Error("get order", "err", err)
    http.Error(w, "internal error", http.StatusInternalServerError)
}
```

Incorrect: discarded error and string matching.

```go
svc.Get(ctx, id) // error ignored

if err != nil && err.Error() == "order not found" { // breaks when wrapped
    // ...
}
```

Incorrect: wraps with `%v`, so `errors.Is` no longer works.

```go
return fmt.Errorf("get order: %v", ErrNotFound)
```

## Common Mistakes

- `if err != nil { return err }` with no context, so the top-level message says only "connection refused".
- Logging at every layer.
- Returning a generic `errors.New("failed")` that loses the cause.
- Panicking on an expected business error.
- Comparing `err == ErrNotFound` on an error that may be wrapped.
- Treating `context.Canceled` as a server error and logging it as a failure.
