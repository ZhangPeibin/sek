# T001 — Apply percentage coupons at every subtotal

**Parent Feature:** F001 Cart pricing rules
**Spec:** `specs/F001-cart-pricing.md`
**Type:** feature

## What to Build

Percentage coupons are applied to cart totals of 100 or more instead of being ignored (AC-01).

## Why This Is a Separate Ticket

It delivers one independent cart pricing rule that can be verified on its own.

## Scope

- Fix the percentage coupon calculation in `app/cart.py` and keep the existing coupon tests passing.

## Out of Scope

- Unrelated cart behavior.

## Requirements

- AC-01

## Blocked by

- None - can start immediately

## Implementation Guidance

- Fix the percentage coupon calculation in `app/cart.py` and keep the existing coupon tests passing.

## Testing Strategy

- Run `python3 -m unittest discover -s tests -q` and confirm the focused tests pass.

## Acceptance Criteria

- [ ] Percentage coupons are applied to cart totals of 100 or more instead of being ignored (AC-01).

## Completion Criteria

- [ ] Required tests pass.
- [ ] No unrelated changes.
