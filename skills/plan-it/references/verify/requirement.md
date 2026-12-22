# Requirement Gate

## Questions

1. Every known requirement, business constraint, actor, and acceptance expectation in the source appears in the brief.
2. Every statement changing observable behavior (scope, rules, errors, limits, or acceptance) is supported by the source or an explicit user answer.
3. `Assumptions` holds only non-behavioral details; a behavior-changing assumption is L1.
4. A vague behavior term (`active`, `immediate`, `offline`, `session`, `revoke`, and similar) has a user-confirmed meaning; an inferred definition is L1.
5. `Confirmed Decisions`, `Known Requirements`, and `Assumptions` neither duplicate nor contradict each other.
6. Every open question names what it blocks; a question that blocks behavior stays open until the user answers.
7. The brief does not design behavior: no state machine, API contract, schema, or concurrency design.
8. The brief adds no requirement the source does not support.

## Counts

Report `known_requirements`, `constraints`, `confirmed_decisions`, `assumptions`, `open_questions`, and `behavior_terms_checked`.
