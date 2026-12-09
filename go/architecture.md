# Go Architecture Rules

## Purpose

Keep business logic independent of transport and storage so it can be tested and changed without dragging the whole application along. Prevent a small service from growing into a pile of packages that only call each other.

## Scope

Applies to Go services and applications. Libraries have a smaller surface and can ignore the layering sections, but the dependency-direction rules still apply.

This file does not mandate one directory layout. Pick a layout that matches the project size. The sizes below are guides, not thresholds; split a file or package when it stops having one responsibility.

## Principles

- Dependencies point inward: transport and storage depend on business logic, not the reverse.
- Define interfaces where they are used, not where they are implemented.
- Add a layer when it earns its keep, not to match a diagram.
- A package should have one reason to change.

## Package layout by project size

### Small service or CLI

A single `main` package plus a few focused packages is enough. Do not create `internal/handler`, `internal/service`, and `internal/repository` for a program with two endpoints.

```text
cmd/app/main.go
internal/orders/     // business logic and its types
internal/store/      // persistence
```

### Medium service

Split by responsibility once the code no longer fits in a few files.

```text
cmd/api/main.go
internal/order/         // domain types, service, errors
internal/order/http.go  // transport adapter for the order module
internal/order/store.go // persistence adapter for the order module
internal/platform/      // config, logging, shared infrastructure
```

### Large service or multiple bounded contexts

Split by domain module first, then by layer inside a module. Avoid a global layer-first tree (`controllers/`, `services/`, `repositories/`) that forces every feature to spread across three distant directories.

```text
cmd/api/main.go
internal/billing/     // domain, service, http, store in one module
internal/orders/
internal/shared/      // cross-module primitives only
```

## Rules

### Layering and responsibilities

1. A handler (transport layer) reads the request, validates its shape, calls the service, and writes the response. It contains no business rules.
2. A service holds business rules. It does not know whether it is called over HTTP, gRPC, a queue, or a CLI.
3. A repository stores and loads data. It does not decide business outcomes.
4. A handler must not call a repository directly. Route the call through the service.
5. Do not put business rules in the repository, the handler, or SQL. Rules live in the service or the domain types.

### Dependency direction

6. Business logic must not import a transport framework (HTTP router, gRPC, GraphQL) or a database driver.
7. Define interfaces in the package that consumes them. A service defines the storage interface it needs; the storage package implements it.
8. Keep interface definitions small. One or two methods is normal. Do not pre-define a large interface "for the future".
9. Pass dependencies through an explicit constructor. Do not reach for a global variable or a package-level singleton.

### Interfaces and abstraction

10. Accept interfaces, return concrete types. A constructor returns `*Service`, not an interface.
11. Do not create an interface until there is a second implementation or a test that needs it. A single implementation plus an interface is usually noise. A test that needs a fake counts as a reason, so a service that must be tested without a database may define a small storage interface from the start.
12. Do not wrap a standard library type in a custom interface unless you need to swap it. `time.Now` through a `Clock` interface is fine when tests need to control time.
13. Name an interface after what it does, not after the implementation: `OrderStore`, not `PostgresOrderStoreInterface`.

### Organizing a large module

14. Keep a domain module cohesive: its types, service, transport adapter, and storage adapter can live together.
15. Share code across modules only when it is genuinely generic. A helper used by one module stays in that module.
16. Avoid import cycles. If two packages need each other, the shared type belongs in a third package or the split is wrong.
17. Put `main` wiring in `cmd/`. Construct dependencies there and pass them down.

### Construction and lifecycle

18. Construct dependencies explicitly in `main` or a small `app` package. No hidden initialization in `init()`.
19. Give long-running work a shutdown path: pass `context.Context`, cancel it, and wait for goroutines to finish.

## Examples

Handler validates shape, service holds the rule:

```go
func (h *OrderHandler) Create(w http.ResponseWriter, r *http.Request) {
    var req createOrderRequest
    if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
        http.Error(w, "invalid request", http.StatusBadRequest)
        return
    }
    order, err := h.orders.Create(r.Context(), req.toInput())
    switch {
    case errors.Is(err, order.ErrBelowMinimum):
        http.Error(w, "order below minimum", http.StatusUnprocessableEntity)
    case err != nil:
        h.log.Error("create order", "err", err)
        http.Error(w, "internal error", http.StatusInternalServerError)
    default:
        writeJSON(w, http.StatusCreated, order)
    }
}
```

Service holds the rule and knows nothing about HTTP:

```go
func (s *Service) Create(ctx context.Context, in CreateInput) (*Order, error) {
    if in.Total < s.minTotal {
        return nil, ErrBelowMinimum
    }
    return s.store.Save(ctx, NewOrder(in))
}
```

Consumer-defined interface:

```go
package order

type Store interface {
    Save(ctx context.Context, o *Order) (*Order, error)
}
```

Do not define the interface in the storage package and import it upward.

## Common Mistakes

- A `services/` folder where every business rule becomes a god-object.
- Handler code that validates business rules, so the same rule is re-implemented in the CLI.
- An interface for every struct, with one implementation.
- `init()` that opens a database or reads config, making tests order-dependent.
- Importing the database driver into the domain package.
- Creating a new package for every file.
