# Project context: Shop

Shop is a Python commerce service.

- Python 3.12, FastAPI, SQLAlchemy, PostgreSQL.
- Payments go through Stripe. The `payments` module already creates charges and
  stores the payment intent id on the order.
- The `orders` module owns order state. An order can be paid, cancelled, or
  partially refunded.
- The admin console is a React app used by support.
- The customer order page shows order status and line items.
- Email is sent through the existing `notifications` module.
- Tests use pytest with a Stripe test double.

The imported engineering rules are under `.sek/rules/`.
