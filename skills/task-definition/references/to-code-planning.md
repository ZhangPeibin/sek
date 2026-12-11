# Code Planning

**Goal:** How to split. Turn the Requirement Brief into a Feature graph (DAG) and the global constraints.

## Input

- The approved `requirement-brief.md`.
- The project structure, stack, and existing modules.
- The applicable `rules/team/` and `rules/tech/` rules, and any ADRs.

## Process

1. Read the brief and the project. Note the constraints the project already imposes.
2. Split the requirement by business capability, not by file, table, layer, or delivery channel.
3. Give each Feature a one-line boundary: what it owns and what it does not.
4. Write one line per Feature on why it is not merged into a neighbor: the actor, outcome, or behavior contract that differs.
5. Map every Known Requirement to at least one Feature. List any requirement that maps to none.
6. Build the Feature DAG and check it has no cycle.
7. Derive the implementation order from the DAG.
8. Record global constraints, each with its source (a rule, an ADR, or an existing module).
9. Write `code-plan.md` from `assets/code-plan.md`.
10. Run the Gate, ask for approval, and record it.

## Rules

- A simple requirement may have one Feature. Do not split to look thorough.
- Same actor, same outcome, different delivery channel: one Feature. Different credentials, rules, errors, or security handling: separate Features.
- Do not write feature behavior here (Spec Definition) or cut Tickets (Ticket Breakdown).
- Do not choose libraries or architecture. Technical direction belongs in the Spec and the Ticket.
- A cycle is a stop condition, not a warning.

## Gate

- Every Known Requirement maps to a Feature. No Feature lacks a source requirement.
- Every Feature has a one-line boundary and a split rationale. Boundaries do not overlap.
- The DAG is acyclic. The order matches the dependencies.
- Every global constraint has a source. Nothing conflicts with the Requirement Brief.
- In Strict mode, the user approved it.

## Output

`code-plan.md` from `assets/code-plan.md`.
