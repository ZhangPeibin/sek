# Code Plan: Cart coupon and shipping rules

**Workspace:** `.sek/planning/cart-discount/`
**Requirement:** REQ-001

## Goal

Keep coupon and shipping calculations correct in the cart pricing module.

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | Cart pricing rules | Coupon and shipping calculations in app/cart.py | Shoppers see the correct discounted total and shipping fee |

## Split Rationale

- **F001**: Both rules are one small pricing module with one user outcome.

## Feature Dependencies

None.

## Suggested Order

1. F001

## Requirement Coverage

| Requirement | Covered by |
|---|---|
| REQ-001 | F001 |
| REQ-002 | F001 |

## Global Constraints

- Cart tests run with `python3 -m unittest discover -s tests -q`. source: README.md

## Open Questions

- None.
