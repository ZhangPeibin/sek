# Code Plan Gate

**Input:** `requirement-brief.md` and `code-plan.md`.

Read `protocol.md` first. The orchestrator gives you the record path.

## Questions

1. Every Known Requirement maps to at least one Feature.
2. No Feature exists without a source requirement.
3. Each Feature boundary is one sentence and does not overlap a neighbor.
4. Each Feature has a split rationale that names the actor, outcome, or behavior contract that differs.
5. The Feature DAG is acyclic and the Suggested Order respects every edge.
6. Every global constraint names its source, and no constraint conflicts with the brief.
7. The plan does not write Feature behavior, choose a library, or design architecture.

## Counts

Report `requirements`, `features`, `edges`, and `constraints`. A plan with no checked count is not verified.
