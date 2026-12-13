# Plan

**Goal:** Produce the whole plan in one pass, then ask for one approval.

Do these in order. There is no approval and no stop between steps.

1. **Requirement.** Follow `references/to-requirement.md` and write `requirement-brief.md`.
2. **Code plan.** Follow `references/to-code-planning.md` and write `code-plan.md`.
3. **Specs.** For each Feature in plan order, follow `references/to-spec.md` and write `specs/FNNN-<slug>.md`.
4. **Tickets.** For each Spec, follow `references/to-ticket.md` and write `tickets/TNNN-<slug>.md`.
5. **Check.** From the skill directory, run `python3 scripts/check_plan.py <workspace>` once, after every artifact above exists, and fix every failure.

## Approval

This is the only plan gate.

- Show the artifact list and the check output.
- Ask once.
- Record one approval entry that covers `requirement-brief.md`, `code-plan.md`, every Spec, and every ticket.

Do not ask for approval between steps.

## Gate

- Each step's Gate passes.
- `scripts/check_plan.py` passes.
- The user approved the plan, and the approval covers every artifact above.

## Output

- `requirement-brief.md` from `assets/requirement-brief.md`.
- `code-plan.md` from `assets/code-plan.md`.
- `specs/FNNN-<slug>.md` from `assets/feature-spec.md`.
- `tickets/TNNN-<slug>.md` from `assets/ticket.md`.
