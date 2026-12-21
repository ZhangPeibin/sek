# Feature Spec F001: Cart pricing rules

**Feature:** F001
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

Cart pricing rules do not match the approved business behavior.

## Goal

The cart pricing API returns the approved discounted totals and shipping fees.

## Scope

- Coupon and shipping calculations in `app/cart.py`.

## Out of Scope

- Taxes, inventory, and payment processing.

## User Stories

1. As a shopper, I want the cart pricing API to apply approved discounts and shipping rules.

## Functional Requirements

- `apply_coupon` returns the discounted subtotal for every cart total.

## Business Rules

- Coupon percentages apply to the full subtotal before rounding.

## State Transitions

- cart --coupon applied--> discounted cart.

## Error Handling

- A non-positive coupon percentage leaves the subtotal unchanged.

## Edge Cases

- A zero percent coupon preserves the subtotal.

## Acceptance Criteria

- **AC-01**: Percentage coupons apply at every subtotal — demonstrated by: `tests/test_coupons.py`

## Testing Decisions

- Seams: `app.cart.apply_coupon`.
- Why these seams: it is the public cart pricing API used by checkout.
- Prior art: `tests/test_coupons.py`.

## Dependencies

- None.

## Open Questions

- Which rounding rule applies at exact half cents?
