# Code Plan: Cart coupon rule

**Workspace:** `.sek/planning/cart-discount/`
**Requirement:** REQ-001

## Goal

Keep percentage coupon calculations correct in the cart pricing module.

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | Cart coupon rule | Percentage coupon calculation in app/cart.py | Shoppers see the correct discounted total |

## Split Rationale

- **F001**: One small pricing rule with one user outcome.

## Feature Dependencies

None.

## Suggested Order

1. F001

## Requirement Coverage

| Requirement | Covered by |
|---|---|
| REQ-001 | F001 |

## Global Constraints

- Cart tests run with `python3 -m unittest discover -s tests -q`. source: README.md

## Open Questions

- None.
