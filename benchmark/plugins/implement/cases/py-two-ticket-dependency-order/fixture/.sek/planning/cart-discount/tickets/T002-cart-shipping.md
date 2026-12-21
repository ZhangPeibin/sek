# T002 — Waive shipping for subtotals of 50 or more

**Parent Feature:** F001 Cart pricing rules
**Spec:** `specs/F001-cart-pricing.md`
**Type:** feature

## What to Build

Shipping is free at subtotals of 50 or more and costs 5 below that (AC-02).

## Why This Is a Separate Ticket

It delivers one independent cart pricing rule that can be verified on its own.

## Scope

- Implement the free-shipping threshold in `app/cart.py` so the shipping tests pass.

## Out of Scope

- Unrelated cart behavior.

## Requirements

- AC-02

## Blocked by

- T001

## Implementation Guidance

- Implement the free-shipping threshold in `app/cart.py` so the shipping tests pass.

## Testing Strategy

- Run `python3 -m unittest discover -s tests -q` and confirm the focused tests pass.

## Acceptance Criteria

- [ ] Shipping is free at subtotals of 50 or more and costs 5 below that (AC-02).

## Completion Criteria

- [ ] Required tests pass.
- [ ] No unrelated changes.
