# Stage 3 — Spec Definition

**Goal:** What exactly. Turn each Feature into one Spec that defines observable behaviour.

**One Feature, one Spec.** Never merge two Features into one Spec, and never write a Spec for a Feature that is not in the Code Plan.

## Input

- `code-plan.md`: the Feature list, boundaries, and order.
- `requirement-brief.md`: confirmed decisions, assumptions, open questions.
- Project context, the applicable rules, the domain glossary, and any ADRs.

## Process

Work through the Features in Code Plan order. For each:

1. Read its one-line boundary and the requirements it came from.
2. Write the Spec from `assets/feature-spec.md`.
3. Define behaviour, not implementation: what happens, in which state, on success and failure.
4. Derive acceptance criteria from the Requirement Brief's acceptance expectations. Make each one observable and verifiable, and number them `AC-01` onward.
5. Sketch the test seams: prefer existing seams, use the highest seam that works, and propose as few new seams as possible. Confirm them with the user, then record them in Testing Decisions.
6. Ask about any business decision that is still unconfirmed. Do not pick an answer.
7. Run the quality and handoff checks.
8. Show the Spec, get approval, and record it for this Spec only.
9. Move to the next Feature.

Approving F001 never approves F002.

## Rules

- No file paths and no code snippets. They go stale. Exception: a decision-encoding snippet from a prototype (state machine, schema, type shape), trimmed to the decision and marked as prototype-derived.
- Acceptance criteria describe a user or operator outcome, not a component. "The operator can distinguish a missing sample from a measured zero" is a criterion; "add a sampler" is not.
- Do not design the database, the API transport, or the code. Describe the interface behaviour only where behaviour depends on it.
- Do not add scope that the Code Plan did not give this Feature.
- If two Specs conflict, report both statements and ask. Do not resolve it by choosing one.
- Technical constraints from the rules belong here only when they change observable behaviour.

## Quality check

- Covers the Feature's requirements.
- User stories and acceptance criteria are verifiable.
- Business rules are confirmed.
- State transitions are complete where the Feature has states.
- Errors and edge cases have defined behaviour.
- Scope and Out of Scope are explicit.
- No contradictory behaviour inside the Spec.
- No file paths or code snippets.
- Nothing beyond the Feature boundary.

## Handoff criteria

1. The Feature boundary is clear.
2. Behaviour is complete.
3. Important business rules are confirmed.
4. Acceptance criteria are verifiable and numbered.
5. Key conflicts are resolved or recorded as open questions.
6. The Spec agrees with the Requirement Brief and the Code Plan.
7. In Strict mode, the user approved this Spec.

## Output

`specs/FNNN-<slug>.md` from `assets/feature-spec.md`.
