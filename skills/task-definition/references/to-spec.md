# Spec Definition

**Goal:** What exactly. Turn each Feature into one Spec that defines observable behavior.

**One Feature, one Spec.** Never merge two Features into one Spec. Never write a Spec for a Feature that is not in the Code Plan.

## Input

- `code-plan.md`: Feature list, boundaries, and order.
- `requirement-brief.md`: confirmed decisions, assumptions, open questions.
- Project context, the applicable rules, the domain glossary, and any ADRs.

## Process

For each Feature, in Code Plan order:

1. Read its boundary and the requirements it came from.
2. Write the Spec from `assets/feature-spec.md`.
3. Define behavior, not implementation: what happens, in which state, on success and on failure.
4. Derive acceptance criteria from the brief's acceptance expectations. Make each one observable and verifiable. Number them `AC-01` onward.
5. Sketch the test seams. Prefer existing seams, use the highest seam that works, and propose as few new seams as possible. Confirm them with the user, then record them in Testing Decisions.
6. Ask about any business decision that is still unconfirmed. Do not pick an answer.
7. From the skill directory, run `python3 scripts/check_plan.py <workspace>` and fix every failure. The script checks that each acceptance criterion names its surface and that tickets cover it.
8. Run the Gate, show the Spec with the check output, get approval for this Spec only, and record it.
9. Move to the next Feature.

## Rules

- An acceptance criterion describes a user or operator outcome, not a component. "The operator can tell a missing sample from a measured zero" is a criterion. "Add a sampler" is not.
- Do not design the database, the API transport, or the code. Describe interface behavior only where behavior depends on it.
- Do not add scope the Code Plan did not give this Feature.
- If two Specs conflict, report both statements and ask. Do not resolve it by picking one.
- Technical constraints from the rules belong here only when they change observable behavior.

## Gate

- The Feature boundary is clear. Behavior is complete: states, errors, and edge cases are defined where the Feature has them.
- Important business rules are confirmed. Scope and Out of Scope are explicit.
- Acceptance criteria are numbered and verifiable, and each names what demonstrates it.
- `scripts/check_plan.py` passes for the workspace.
- No contradiction inside the Spec, and it agrees with the Requirement Brief and the Code Plan.
- No file paths or code snippets. Nothing beyond the Feature boundary.
- In Strict mode, the user approved this Spec.

## Output

`specs/FNNN-<slug>.md` from `assets/feature-spec.md`.
