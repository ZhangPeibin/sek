# Rust Testing Rules

## Purpose

Tests let a change be made with confidence and catch a bug again after it is fixed. A test that cannot fail, or that only exercises the success path, does neither.

## Scope

Applies to all Rust crates. It covers unit and integration tests and does not fix a coverage number.

## Principles

- Test behavior through the public API.
- A test must be able to fail.
- Keep tests deterministic and fast.
- Every fixed bug with a chance of returning gets a regression test.

## Rules

### Structure and naming

1. Put unit tests in a `#[cfg(test)] mod tests` next to the code.
2. Put integration tests in `tests/` and exercise the crate's public API.
3. Name a test after the behavior, for example `rejects_amount_below_minimum`.
4. Use `#[should_panic(expected = "...")]` for a case that must panic, and match the message.

### Assertions and errors

5. Return `Result<(), E>` from a test and use `?` instead of `unwrap` where the test can propagate.
6. Assert on the value or the error variant, not only on a message string.
7. Test error paths, not only the success path.

### Determinism

8. Unit tests must not touch the network, the wall clock, or `sleep`. Inject the client or the clock.
9. Keep integration tests that need a service behind a feature flag or an environment variable.
10. Do not depend on test order or shared mutable state.

### Property tests and regression

11. Use property tests, for example `proptest`, for parsers and encode/decode round trips when it adds value.
12. Fixing a bug with a chance of returning adds a test that fails before the fix.

### Commands

13. Run `cargo test` before submitting.
14. Run `cargo clippy -- -D warnings` and `cargo fmt --check` with the tests.

## Examples

Unit test:

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_amount_below_minimum() {
        let result = parse_amount("-1");
        assert!(matches!(result, Err(AmountError::Negative)));
    }
}
```

Integration test in `tests/orders.rs`:

```rust
use orders::{Order, OrderService};

#[test]
fn get_returns_a_stored_order() -> Result<(), Box<dyn std::error::Error>> {
    let service = OrderService::in_memory();
    service.save(Order::new("1", 100))?;
    let order = service.get("1")?;
    assert_eq!(order.amount, 100);
    Ok(())
}
```

Panic case:

```rust
#[test]
#[should_panic(expected = "amount must be positive")]
fn new_rejects_zero_amount() {
    Order::new("1", 0);
}
```

Incorrect: only the success path and no assertion on the value.

```rust
#[test]
fn parse() {
    assert!(parse_amount("10").is_ok()); // does not check the value
}
```

## Common Mistakes

- `unwrap` in a test where `?` would give a clearer failure.
- Testing only `is_ok()` and not the value.
- `sleep` instead of injecting a clock or waiting on a condition.
- An integration test that needs a live database with no marker.
- A bug fix with no regression test.
