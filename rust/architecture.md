# Rust Architecture Rules

## Purpose

Keep domain logic independent of transport and storage, so it compiles and tests without a server. Prevent a small crate from being split into a workspace of one-function crates.

## Scope

Applies to Rust applications and libraries. A small binary may stay one crate; the dependency direction rules still apply when it grows.

## Principles

- Dependencies point inward: adapters depend on the domain, not the reverse.
- Define traits where they are consumed.
- Prefer the simplest ownership that compiles, not the most flexible.
- Add a crate or trait when a second use exists, not before.

## Rules

### Layout

1. A small project is one crate. Use a workspace when there are several binaries or crates that build and version together.
2. Split by domain first. Inside a domain, split into transport, storage, and application modules only when size justifies it.
3. A domain crate must not depend on a web, database, or CLI crate.
4. Keep the public surface in `lib.rs` intentional. Do not re-export everything from submodules.
5. Put binaries in `src/bin/` or declare them with `[[bin]]`. Do the wiring in `main`.

### Traits and dependencies

6. Define a trait in the crate that consumes it. Keep it to the methods that caller uses.
7. Use generics for static dispatch. Use `dyn Trait` only when you need runtime selection or to keep a type from growing.
8. Do not create a trait for one implementation unless a test or a boundary needs it.
9. Pass dependencies through a constructor or `main`. Do not hide a client in a global.
10. Avoid global mutable state. Use `OnceLock` or `once_cell` only for a true process-wide constant.
11. Document feature flags and test the combinations the project ships.

### Ownership and safety

12. Take borrowed data (`&str`, `&[T]`) in APIs and return owned data only when needed.
13. Do not clone a large structure to satisfy the borrow checker in a hot path. Restructure ownership instead.
14. Do not reach for `Arc<Mutex<T>>` by default. Use it only when shared mutation is real.
15. An `unsafe` block needs a `// SAFETY:` comment that states the invariant it relies on, and a safe wrapper around it.

## Examples

Consumer-defined trait:

```rust
pub struct OrderService<S: OrderStore> {
    store: S,
}

pub trait OrderStore {
    fn find(&self, id: &str) -> Result<Option<Order>, StoreError>;
}

impl<S: OrderStore> OrderService<S> {
    pub fn get(&self, id: &str) -> Result<Order, ServiceError> {
        self.store
            .find(id)?
            .ok_or_else(|| ServiceError::NotFound(id.to_owned()))
    }
}
```

Wiring in `main`:

```rust
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let store = PostgresStore::connect(&config.database_url)?;
    let service = OrderService { store };
    run(service)
}
```

Incorrect: the domain depends on the web framework.

```rust
use axum::extract::State;

pub struct OrderService {
    // ...
}

impl OrderService {
    pub fn get(&self, req: axum::extract::Path<String>) -> impl axum::response::IntoResponse {
        // business logic coupled to the transport
    }
}
```

Unsafe without a safety note:

```rust
let value = unsafe { *raw_ptr }; // no SAFETY comment, no invariant stated
```

## Common Mistakes

- A workspace with a crate per file.
- A domain crate that imports the web or database crate.
- A trait with one implementation and no test using it.
- Cloning a whole struct to end a borrow-checker argument.
- `Arc<Mutex<T>>` as the first answer to sharing.
- `unsafe` with no comment, or a comment that restates the code instead of the invariant.
