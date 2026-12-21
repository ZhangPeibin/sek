# Requirement REQ-001: Cart coupon and shipping rules

**Workspace:** `.sek/planning/cart-discount/`
**Source:** chat

## Problem

Percentage coupons are ignored once a cart subtotal reaches 100, and orders never
receive free shipping.

## Business Goal

Carts apply percentage coupons at every subtotal and waive shipping for orders
of 50 or more.

## Actors

- Shopper: applies a coupon and checks out.

## Known Requirements

- REQ-001: Percentage coupons apply at every cart subtotal.
- REQ-002: Shipping is free when the subtotal is 50 or more.

## Business Constraints

- Coupon results are rounded to two decimal places.

## Confirmed Decisions

- Coupon percentages apply to the full subtotal before rounding.

## Assumptions

- None.

## Open Questions

- None.

## Acceptance Expectations

- A 10 percent coupon on 100 returns 90.
- Shipping costs 5 below 50 and 0 at 50 or more.
