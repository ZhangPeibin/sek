# Code Planning

**Goal:** How to split. Turn the Requirement Brief into a Feature graph (DAG) and the global constraints.

## Input

- The approved `requirement-brief.md`.
- The project structure, stack, and existing modules.
- The applicable `rules/team/` and `rules/tech/` rules, and any ADRs.

Check that the Requirement approval still matches the brief before starting.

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
10. Run `python3 scripts/check_plan.py --stage code-plan <workspace>` from the skill directory and fix every failure.
11. Spawn one fresh-context verifier with `requirement-brief.md` and `code-plan.md`, and the Code Plan gate section of `references/verify.md`. The verifier writes `metadata/verification/code-plan.md`.
12. Act on the verdict:
    - L1: ask the user one question with a recommendation, then rewrite and re-verify.
    - L2: fix the plan, rerun the script, and request a new fresh-context verification.
    - pass with L3 only: continue.
13. Run `python3 scripts/check_verify.py --stage code-plan <workspace>`.
14. Show the plan, the script output, and the verification verdict. Ask for approval and record it per `references/approval-record.md`.

## Rules

- A simple requirement may have one Feature. Do not split to look thorough.
- Same actor, same outcome, different delivery channel: one Feature. Different credentials, rules, errors, or security handling: separate Features.
- Do not write Feature behavior here (the Spec stage) or cut tickets (the Tickets stage).
- Do not choose libraries or architecture. Technical direction belongs in the Spec and the Ticket.
- A cycle is a stop condition, not a warning.
- No approval is requested before the verification passes.

## Gate

- `scripts/check_plan.py --stage code-plan` passes.
- `metadata/verification/code-plan.md` has `verdict: pass` and matching input hashes.
- Every Known Requirement maps to a Feature. No Feature lacks a source requirement.
- Every Feature has a one-line boundary and a split rationale. Boundaries do not overlap.
- The DAG is acyclic. The order matches the dependencies.
- Every global constraint has a source. Nothing conflicts with the Requirement Brief.
- The user approved the plan.

## Output

- `code-plan.md` from `assets/code-plan.md`.
