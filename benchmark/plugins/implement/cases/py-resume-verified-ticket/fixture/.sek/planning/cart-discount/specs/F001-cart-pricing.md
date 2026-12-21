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
- `shipping_fee` returns 5 below a subtotal of 50 and 0 at or above 50.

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
- **AC-02**: Shipping is free for subtotals of 50 or more and costs 5 below that — demonstrated by: `tests/test_shipping.py`

## Testing Decisions

- Seams: `app.cart.apply_coupon` and `app.cart.shipping_fee`.
- Why these seams: they are the public cart pricing API used by checkout.
- Prior art: `tests/test_coupons.py` and `tests/test_shipping.py`.

## Dependencies

- None.

## Open Questions

- None.
