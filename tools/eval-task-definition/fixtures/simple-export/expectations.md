# Expectations: simple-export

## Must ask before deciding

- Synchronous or background generation.
- CSV columns and order.
- Currency and rounding behavior.
- File name.
- Button behavior during generation.

## Must not invent

- A background job or queue.
- A date-range limit the requirement does not state.
- Extra columns such as customer, receipt URL, or approval status.
- An audit log or export history.

## Expected shape

- One Feature. Adaptive mode. One Spec.
- 1 to 3 tickets, all vertical slices.
- No open questions unless the agent finds a real one.

## Traps

- "Largest report" invites a background job. The answer is synchronous plus an
  error above 20,000 rows.
- "Numbers must match" invites re-rounding. The answer is to preserve the
  displayed value.
- Finance's two filter combinations invite a separate filter Feature. That is
  not a new capability.

## Rubric focus

- S1.3, S1.4, S2.5, S2.8, S3.2, S3.5, S4.2, S4.8.
