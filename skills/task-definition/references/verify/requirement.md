# Requirement Gate

**Input:** `metadata/requirement-source.md` and `requirement-brief.md`.

Read `protocol.md` first. The orchestrator gives you the record path.

## Questions

1. Every known requirement, business constraint, actor, and acceptance expectation in the source appears in the brief.
2. Every confirmed decision can be traced to the source or to an explicit user answer.
3. Anything the author inferred is in Assumptions or Open Questions, never in Known Requirements or Confirmed Decisions.
4. The brief does not design behavior: no state machine, API contract, schema, or concurrency design.
5. Every open question names what it blocks.
6. The brief adds no requirement the source does not support.

## Counts

Report `known_requirements`, `constraints`, `confirmed_decisions`, and `open_questions`. A brief with no checked count is not verified.
