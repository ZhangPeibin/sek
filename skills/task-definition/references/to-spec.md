# Spec Definition

**Goal:** What exactly. Turn each Feature into one Spec that defines observable behavior.

**One Feature, one Spec.** Never merge two Features into one Spec. Never write a Spec for a Feature that is not in the Code Plan.

## Input

- The approved `code-plan.md`: Feature list, boundaries, and order.
- `requirement-brief.md` for confirmed decisions, assumptions, and open questions.
- Project context, the applicable rules, the domain glossary, and any ADRs.

Check that the Code Plan approval still matches the plan before starting.

## Process

1. For each Feature in Code Plan order, write `specs/FNNN-<slug>.md` from `assets/feature-spec.md`:
   - define behavior, not implementation: what happens, in which state, on success and on failure,
   - derive acceptance criteria from the brief's acceptance expectations, make each one observable and verifiable, and number them `AC-01` onward,
   - sketch the test seams. Prefer existing seams, use the highest seam that works, and propose as few new seams as possible. Confirm them with the user, then record them in Testing Decisions,
   - ask about any business decision that is still unconfirmed. Do not pick an answer.
2. After every Spec exists, run `python3 scripts/check_plan.py --stage specs <workspace>` from the skill directory and fix every failure.
3. For each Spec, spawn one fresh-context verifier with `code-plan.md` and that Spec, and the Spec gate section of `references/verify.md`. The verifier writes `metadata/verification/specs/FNNN.md`.
4. Act on each verdict:
   - L1: ask the user one question with a recommendation, then rewrite the Spec, rerun the stage script, and request a new verification for that Spec.
   - L2: fix the Spec, rerun the stage script, and request a new fresh-context verification for that Spec.
   - pass with L3 only: continue.
5. Run `python3 scripts/check_verify.py --stage specs <workspace>`.
6. Show every Spec, the script output, and each verification verdict. Ask once for approval of the Spec set and record it per `references/approval-record.md`.

The stage approval covers every Spec produced in this stage. A later change to one Spec invalidates the Specs approval and every downstream approval.

## Rules

- An acceptance criterion describes a user or operator outcome, not a component. "The operator can tell a missing sample from a measured zero" is a criterion. "Add a sampler" is not.
- Do not design the database, the API transport, or the code. Describe interface behavior only where behavior depends on it.
- Do not add scope the Code Plan did not give this Feature.
- If two Specs conflict, report both statements and ask. Do not resolve it by picking one. Final Check also checks the whole set.
- Technical constraints from the rules belong here only when they change observable behavior.
- The verifier reads only the Code Plan and its Spec. Do not give it the brief, the other Specs, or the conversation.
- No approval is requested before every verification passes.

## Gate

- `scripts/check_plan.py --stage specs` passes.
- Every `metadata/verification/specs/FNNN.md` has `verdict: pass` and matching input hashes.
- Every Feature has exactly one Spec. The Feature boundary is clear.
- Behavior is complete: states, errors, and edge cases are defined where the Feature has them.
- Important business rules are confirmed. Scope and Out of Scope are explicit.
- Acceptance criteria are numbered and verifiable, and each names what demonstrates it.
- No contradiction inside a Spec, and each Spec agrees with the Code Plan.
- No file paths or code snippets. Nothing beyond the Feature boundary.
- The user approved the Spec set.

## Output

- `specs/FNNN-<slug>.md` from `assets/feature-spec.md`, one per Feature.
- `metadata/verification/specs/FNNN.md`, one per Spec.
