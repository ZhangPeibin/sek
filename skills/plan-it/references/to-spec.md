# Spec Definition

**Goal:** One Spec per Feature in the Code Plan, defining observable behavior.

## Input

- The approved `code-plan.md`: Feature list, boundaries, and order.
- `requirement-brief.md`: confirmed decisions, assumptions, and open questions.
- Project context, applicable rules, domain glossary, ADRs.

## Process

1. For each Feature in Code Plan order, write `specs/FNNN-<slug>.md` from `assets/feature-spec.md`:
   - Define behavior, not implementation: what happens, in which state, on success and failure.
   - Derive observable, verifiable acceptance criteria from the brief's expectations; number them `AC-01` onward.
   - Choose test seams: prefer existing and highest seams, add as few as possible, record them in Testing Decisions, and show them in the Plan approval summary. Ask the user separately only when adding a new seam or when the choice changes scope or behavior.
   - Ask about any unconfirmed business decision; never pick an answer.
2. Run the producing-stage loop in `SKILL.md` for `references/verify/spec.md`; start one verifier per Spec.

## Rules

- An acceptance criterion describes a user or operator outcome, not a component ("The operator can tell a missing sample from a measured zero", not "Add a sampler").
- Do not design the database, API transport, or code; describe interface behavior only where behavior depends on it.
- If two Specs conflict, report both statements and ask; do not pick one.
- Technical constraints from the rules belong here only when they change observable behavior.
- No file paths or code, except a `prototype-derived` decision snippet (state machine, schema, type shape) trimmed to the decision.

## Output

`specs/FNNN-<slug>.md` and `metadata/verification/specs/FNNN.md`.
