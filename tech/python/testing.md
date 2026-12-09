# Python Testing Rules

## Purpose

Tests let a change be made with confidence and catch a bug again after it is fixed. A test that cannot fail, or that tests a mock instead of behavior, does neither.

## Scope

Applies to all Python code. It covers unit and integration tests and does not fix a coverage number.

## Principles

- Test behavior through the public surface, not private attributes.
- A test must be able to fail. If you cannot name the bug it catches, delete it.
- Prefer a small fake over a mock when the interface is small.
- Every fixed bug with a chance of returning gets a regression test.

## Rules

### Structure and naming

1. Use pytest. Name files `test_*.py` and functions `test_*`.
2. Name a test after the behavior, for example `test_rejects_order_below_minimum`.
3. Put unit tests next to the code or under `tests/`; pick one layout per project and keep it.

### Parametrization and fixtures

4. Use `@pytest.mark.parametrize` when the same behavior has several inputs.
5. Include the interesting cases: empty, zero, negative, boundary, and one valid case.
6. Use fixtures for setup and teardown. Keep the fixture scope as narrow as the test allows.

### Mocks and fakes

7. Prefer a hand-written fake that implements a `Protocol` over `unittest.mock` when the interface is small.
8. Do not assert that a mock was called unless the call itself is the requirement, such as "the email is sent once".
9. Do not mock the code under test.
10. A fake must match the real contract, including the errors it raises.

### Assertions and errors

11. Use `pytest.raises(ExpectedError, match="...")` for an expected exception.
12. Assert on the value or the error kind, not on a message string alone.

### Determinism

13. Unit tests must not touch the network, the wall clock, or `sleep`. Inject the client, freeze time, or pass a clock.
14. Mark integration tests, for example `@pytest.mark.integration`, and run them in a separate stage.
15. Do not depend on test order or shared mutable state.

### Coverage and regression

16. Use coverage to find untested paths, not as a gate that rewards assertion-free tests.
17. Critical paths (money, auth, data loss) need direct tests, whatever the overall percentage.
18. Fixing a bug with a chance of returning adds a test that fails on the old code.

## Examples

Parametrized test:

```python
import pytest
from orders.pricing import parse_amount


@pytest.mark.parametrize(
    ("raw", "want"),
    [("0", 0), ("1250", 1250), ("-1", None), ("", None)],
)
def test_parse_amount(raw: str, want: int | None) -> None:
    if want is None:
        with pytest.raises(ValueError):
            parse_amount(raw)
    else:
        assert parse_amount(raw) == want
```

Regression test:

```python
def test_cancel_does_not_charge_twice() -> None:
    orders.cancel(order_id)
    orders.cancel(order_id)
    assert payments.count_for(order_id) == 1
```

Incorrect: testing the mock, not the behavior.

```python
def test_cancel() -> None:
    gateway = Mock()
    orders.cancel(order_id, gateway=gateway)
    gateway.refund.assert_called_once()  # proves a call, not a correct refund
```

## Common Mistakes

- A test with no assertion.
- `time.sleep` instead of waiting on a condition or injecting a clock.
- Mocking everything, so the test passes while the real integration breaks.
- Depending on test order.
- Deleting a flaky test instead of making it deterministic.
- A bug fix with no regression test.
