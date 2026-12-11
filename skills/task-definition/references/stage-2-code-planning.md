# Stage 2 — Code Planning

**Goal:** How to split. Turn the Requirement Brief into a Feature DAG and the global constraints.

This is the step a developer takes after the product states the requirement: draw the work as a graph of Features, then order it.

## Input

- The approved `requirement-brief.md`.
- The project structure, stack, and existing modules.
- The applicable `rules/team/` and `rules/tech/` rules.
- Existing architecture notes and ADRs.

## Process

1. Read the brief and the project. Note the constraints the project already imposes.
2. Split the requirement by business capability, not by file, table, layer, or delivery channel.
3. Give every Feature a one-line boundary: what it owns and what it does not.
4. Write one line per Feature explaining why it is not merged into a neighbour: the actor, outcome, or behaviour contract that differs.
5. Map every Known Requirement to at least one Feature. List any requirement with no Feature.
6. Build the Feature DAG. Check it has no cycle.
7. Decide the implementation order from the DAG.
8. Record global constraints that apply across Features, each with its source (a rule, an ADR, or an existing module).
9. Write `code-plan.md` from `assets/code-plan.md`.
10. Run the checks, then ask for approval and record it.

## Rules

- A simple requirement may have one Feature. Do not split to look thorough.
- Same actor, same outcome, different delivery channel: one Feature. Different credential, rules, errors, or security handling: separate Features.
- Do not write feature behaviour here. That is Stage 3.
- Do not cut Tickets. That is Stage 4.
- Do not choose libraries or architecture. Technical direction belongs in the Spec and the Ticket.
- A cycle is a stop condition, not a warning.
- If a requirement has no Feature, say so; do not hide it.

## Quality check

- Every Known Requirement maps to a Feature.
- No Feature lacks a source requirement.
- Every Feature has a one-line split rationale.
- Boundaries do not overlap.
- The DAG is acyclic.
- The order matches the dependencies.
- Every global constraint has a source.

## Handoff criteria

1. Feature list is complete.
2. Every Feature has a one-line boundary.
3. Dependencies form a DAG.
4. An order is given.
5. Global constraints are recorded with sources.
6. Nothing conflicts with the Requirement Brief.
7. In Strict mode, the user approved it.

## Output

`code-plan.md` from `assets/code-plan.md`.
