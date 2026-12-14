# Spec Gate

**Input:** `code-plan.md` and one Spec.

Read `protocol.md` first. The orchestrator gives you the record path.

## Questions

1. The Spec stays inside its Feature boundary.
2. Behavior is complete where the Feature has states, errors, or edge cases.
3. Every business rule is confirmed. Unconfirmed rules are in Open Questions.
4. Every acceptance criterion is observable, numbered, and names what demonstrates it.
5. No acceptance criterion describes a component instead of an outcome.
6. No file path or code snippet, except a `prototype-derived` decision excerpt.
7. The Spec agrees with the Code Plan and does not contradict itself.
8. The Spec adds no Feature outside the plan.

## Counts

Report `criteria`, `business_rules`, `states`, `errors`, and `edge_cases`. A Spec with no checked count is not verified.
