# Requirement REQ-001: Cart coupon rule

**Workspace:** `.sek/planning/cart-discount/`
**Source:** chat

## Problem

Percentage coupons are ignored once a cart subtotal reaches 100.

## Business Goal

Carts apply percentage coupons at every subtotal.

## Actors

- Shopper: applies a coupon and checks out.

## Known Requirements

- REQ-001: Percentage coupons apply at every cart subtotal.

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
