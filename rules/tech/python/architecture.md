# Python Architecture Rules

## Purpose

Keep business logic independent of the web framework and the database, so it can be tested without a server and reused by a CLI or a worker. Prevent a small service from growing layers it does not need.

## Scope

Applies to Python applications and libraries. A one-file script may stay one file; the layering rules still apply when that script grows.

## Principles

- Dependencies point inward: transport and storage depend on business logic, not the reverse.
- Define interfaces where they are consumed.
- Add a layer when it earns its keep, not to match a diagram.
- Importing a package must not perform I/O.

## Rules

### Layout

1. Package by feature for a multi-module app: `orders/` holds its models, service, repository, and transport adapter. Do not spread one feature across `models/`, `services/`, and `views/`.
2. Keep a small tool as one module. Do not create `services/`, `repositories/`, and `dtos/` for a script that has one job.
3. Keep `__init__.py` free of I/O and side effects. Importing a package must not open a connection, read configuration, or start a thread.
4. Put construction and wiring in an entry point: `__main__.py`, `main.py`, or a console-script entry.

### Layering and responsibilities

5. Business logic must not import a web framework request or response type, an ORM session, or an argument parser. Accept plain values and return plain values.
6. A handler validates the request shape, calls the service, and maps the result to a response. It holds no business rules.
7. A repository stores and loads data. It does not decide business outcomes.
8. Do not put business rules in the repository, the handler, or SQL. Rules live in the service or the domain types.

### Interfaces and dependencies

9. Define a `typing.Protocol` in the module that consumes a dependency. The storage or client module implements it.
10. Keep the protocol small, one or two methods. Do not define a large interface for a guessed future.
11. Pass dependencies through a constructor or function argument. Do not read a global client or a module-level connection at import time.
12. Do not create an interface until a second implementation or a test needs it.
13. Avoid circular imports. Move a shared type to a small module both sides can import.

### Types and configuration

14. Add type hints to public functions and methods. Use `from __future__ import annotations` when forward references help.
15. Use a `dataclass`, `pydantic`, or `attrs` model at a boundary. Do not pass a raw `dict` deep into business logic.
16. Read configuration from the environment or a config object at startup. Do not hard-code credentials or endpoints.

### Parsing external data

19. Validate the shape of parsed JSON, TOML, or YAML at the boundary before using it. Reject a non-mapping root, a missing key, and a wrong type with a domain error that names the source.

### Filesystem paths

20. Check `Path.is_symlink()` on the path before calling `resolve()`. `resolve()` follows links, so a later symlink check no longer sees the link.

### Dependencies

21. Declare dependencies in `pyproject.toml` and commit the lockfile the project uses.
22. Do not add a dependency for something the standard library covers.

## Examples

Consumer-defined protocol:

```python
from typing import Protocol
from orders.models import Order


class OrderStore(Protocol):
    def find(self, order_id: str) -> Order | None: ...
```

Service without framework or ORM imports:

```python
class OrderService:
    def __init__(self, store: OrderStore) -> None:
        self._store = store

    def get(self, order_id: str) -> Order:
        order = self._store.find(order_id)
        if order is None:
            raise OrderNotFound(order_id)
        return order
```

Incorrect: the service imports the web framework and the ORM.

```python
from flask import request
from app.db import Session


def get_order(order_id):
    row = Session.query("SELECT * FROM orders WHERE id = ?", order_id)
    return {"data": row}, 200
```

Incorrect: I/O at import time.

```python
# orders/__init__.py
from app.db import connect

db = connect()  # runs on every import
```

## Common Mistakes

- A `services/` package where every rule becomes one large module.
- A handler that validates business rules, so a CLI re-implements them.
- A protocol or ABC for every class, with one implementation.
- Connecting to the database in `__init__.py`.
- Passing a SQLAlchemy session into business logic.
- Creating a package for every file.
