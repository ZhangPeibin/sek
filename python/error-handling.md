# Python Error Handling Rules

## Purpose

Python exceptions carry control flow and context. Handled badly, an error is swallowed, the cause is lost, or a user sees an internal message. These rules keep the cause and decide where an error becomes a response.

## Scope

Applies to all Python code in services, libraries, workers, and CLIs.

## Principles

- Catch the narrowest exception you can handle.
- Preserve the cause when you raise a new error.
- Handle an error at the boundary that can act on it.
- Never hide a failure to make output look clean.

## Rules

1. Do not use a bare `except:`. Catch the specific exception types you can handle.
2. Do not write `except Exception: pass`, and do not log and continue without a decision. Either handle the error or let it propagate.
3. Re-raise with a bare `raise` to keep the original traceback. Do not write `raise err`, which resets the traceback.
4. Wrap with `raise NewError(...) from err` to keep the cause.
5. Define domain exceptions such as `OrderNotFound` and raise them instead of a generic `Exception`.
6. Catch broad exceptions only at a boundary: a request handler, a worker loop, or a CLI `main`. Convert them to a user response and log the detail.
7. Use a context manager (`with`) for a resource. Do not hand-roll `try`/`finally` when a context manager exists.
8. Do not put secrets, tokens, or full request bodies in an exception message.
9. Do not use exceptions for ordinary control flow when a simple check is clearer.
10. Use `finally` only for cleanup that a `with` block cannot express.

## Examples

Preserve the cause:

```python
def load_order(store: OrderStore, order_id: str) -> Order:
    try:
        return store.fetch(order_id)
    except RecordNotFound as err:
        raise OrderNotFound(order_id) from err
```

Boundary converts and logs:

```python
def handle(request: Request) -> Response:
    try:
        order = service.get(request.order_id)
    except OrderNotFound:
        return Response(status_code=404, body={"error": "order_not_found"})
    except Exception:
        log.exception("get order failed")
        return Response(status_code=500, body={"error": "internal_error"})
    return Response(status_code=200, body=order.to_dict())
```

Incorrect: swallowed error.

```python
try:
    send_receipt(order)
except Exception:
    pass  # the receipt is lost and nobody knows
```

Incorrect: loses the cause and the traceback.

```python
try:
    parse(payload)
except ValueError as err:
    raise ConfigError("bad payload")  # no "from err"
```

## Common Mistakes

- A bare `except:` that also catches `KeyboardInterrupt` and `SystemExit`.
- `raise err` instead of `raise`.
- Logging the error and then returning `None`, so the caller continues with bad state.
- Catching `Exception` deep in the code instead of at a boundary.
- Putting a password or token into a message that reaches a log or a client.
