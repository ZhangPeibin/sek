# Rust Error Handling Rules

## Purpose

Rust separates recoverable errors (`Result`) from unrecoverable bugs (panic). Using the wrong one turns a bad input into a crash, or hides a failure behind an `unwrap`. These rules keep the distinction and the cause.

## Scope

Applies to all Rust crates. A short script may use `expect` at a proven invariant, but library code must not.

## Principles

- Recoverable failure returns `Result`. A programmer bug may panic.
- Propagate with `?` and add context at the boundary.
- Libraries define concrete errors. Applications may erase them at the edge.
- Preserve the source error.

## Rules

1. Return `Result<T, E>` for an expected failure: bad input, missing record, I/O error.
2. Do not call `unwrap` in library code. `expect` is allowed only for a proven invariant, and its message must state that invariant.
3. Propagate with `?`. Add context where the error crosses a boundary.
4. A library defines a concrete error enum that callers can match, for example with `thiserror`.
5. Do not use `String` as the error type in a library API callers need to match.
6. Implement `Display` and `std::error::Error`. Preserve the source with `#[from]` or `source()`.
7. Do not `panic!` for an expected failure such as invalid user input or a missing file. Return an error.
8. Use `panic!`, `assert!`, and `debug_assert!` for programmer invariants only.
9. Do not put secrets or tokens in an error message.
10. In `main`, return `Result<(), E>` or print the error and exit non-zero. Do not `unwrap` a user-facing failure.

## Examples

Library error with a source:

```rust
use thiserror::Error;

#[derive(Debug, Error)]
pub enum StoreError {
    #[error("connection failed")]
    Connection(#[from] std::io::Error),
    #[error("order {0} not found")]
    NotFound(String),
}
```

Propagate and add context at the boundary:

```rust
fn load_order(store: &dyn OrderStore, id: &str) -> Result<Order, ServiceError> {
    let order = store.find(id).map_err(ServiceError::Store)?;
    order.ok_or_else(|| ServiceError::NotFound(id.to_owned()))
}
```

Application-level context:

```rust
use anyhow::{Context, Result};

fn run() -> Result<()> {
    let config = load_config().context("load config")?;
    serve(config).context("serve")?;
    Ok(())
}
```

Incorrect: a library panics on bad input.

```rust
pub fn parse_amount(raw: &str) -> i64 {
    raw.parse().unwrap() // panics on invalid input
}
```

Incorrect: loses the source.

```rust
#[derive(Debug)]
pub struct ConfigError;

impl std::fmt::Display for ConfigError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "bad config")
    }
}
// no source, so the io::Error cause is gone
```

## Common Mistakes

- `unwrap` on parsed user input.
- `expect("failed")` that does not name the invariant.
- A library returning `anyhow::Error`, so callers cannot match the kind.
- `panic!` for a missing file or an invalid request.
- Losing the source by formatting the error into a new string.
