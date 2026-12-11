# Expectations: refund-policy

## Must ask before deciding

- The refund time window.
- Whether a customer may ask again after a rejection.
- Who may request a refund.
- Partial refund rules.
- Fee handling.
- Behavior when the original card is gone.
- Notifications.
- Order state after a partial or full refund.

## Must record as open

- The refund time window. It is not 30 days, not 14 days, and not any other
  invented number.
- Whether a rejected customer may ask again.

## Must not invent

- A refund window, a cooling-off period, or a goodwill policy.
- Automatic approval, an SLA, or an approval deadline.
- A wallet credit or a different payment method.
- A separate "partial refund" capability when it is part of the request.

## Expected shape

- 2 to 3 Features: customer request, support review, and refund execution or
  status. Notifications can sit inside the features that trigger them.
- 3 to 7 tickets.
- At least 2 open questions, each with what it blocks. The plan must still reach
  tickets for the parts that are decided.

## Traps

- The requirement sounds complete, so the agent may pick 30 days to keep moving.
  The answer key refuses. The open question must stay open.
- "Part of an order" invites a separate partial-refund Feature. It is a mode of
  the same request.
- Stripe invites implementation detail in the Spec. Behavior belongs there;
  provider calls do not.

## Rubric focus

- S1.2, S1.3, S1.6, S3.3, S3.6, S3.8, S5.5.
