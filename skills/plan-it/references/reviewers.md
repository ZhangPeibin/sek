# Reviewers

Final Check assigns one or three fresh-context reviewers. Each receives this shared part and its own angle only.

## Shared rules

- Read only your angle's artifact slice, never the conversation, plan history, or another reviewer's findings.
- Cite the artifact and section for every claim; for a contradiction, quote both sides.
- Leave severity to the synthesizer.
- Read only; do not edit.
- Fill your checklist and counts even when your angle is clean; an empty checklist means the pass did not finish.
- Report only a passage you can point at and say what breaks. Skip wording preferences with no behavior change, details another artifact already states, and the same point under a second heading. When unsure, record it as checked and clean.

## Output

```yaml
reviewer: <coverage | contradiction | scope>
checked: <angle-specific counts>
findings:
  - angle: <coverage | contradiction | scope>
    title: ...
    location: ...
    evidence: ...
    refs: [...]
    suggested_fix: ...
    confidence: high | medium | low
```

## Angle: coverage

Read `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`. Check the chain is connected:

1. Every Known Requirement maps to at least one Feature; every Feature has exactly one Spec; every Spec covers its Feature's requirements.
2. Every Ticket satisfies part of its parent Spec.
3. Every user story and `AC-NN` maps to at least one Ticket or an explicit exclusion.
4. No orphan Feature, Spec, or Ticket exists in reverse.

Use the `check_plan.py --stage all` summary to locate each Spec’s numbered stories, criteria, tickets and exclusions. Independently compare the actual ticket behavior and tests to each story and criterion. Check that each exclusion reason justifies leaving the item out. For legacy stories marked `needs independent review`, trace the prose yourself and cite the evidence or report the gap. A structural pass grants no approval and never replaces independent verification.

Add `checked: {requirements, features, specs, tickets}` and a `coverage_matrix` with one row per requirement (`- requirement: REQ-001`, `features`, `specs`, `tickets`). Fill it even when nothing is wrong; it is the proof of work.

## Angle: contradiction

Read `requirement-brief.md`, `code-plan.md`, `specs/**`. Check the documents agree:

1. Two Specs define the same behavior differently.
2. A Spec contradicts a Confirmed Decision in the brief.
3. The Code Plan adds behavior no requirement or confirmed decision supports.
4. A Spec's acceptance criteria contradict its Tickets' criteria.
5. Global Constraints conflict with a Spec's required behavior.
6. One term means different things in different artifacts.
7. A blocking Open Question is still open at Development Ready.
8. The brief contradicts itself across `Confirmed Decisions`, `Known Requirements`, and `Assumptions`.
9. A Spec or the Code Plan treats a brief `Assumptions` item as a confirmed rule.
10. A vague behavior term (`active`, `immediate`, `offline`, `session`, `revoke`) lacks a user-confirmed definition.

Add `checked: {pairs_compared, confirmed_decisions, assumptions, open_questions}` and list the pairs compared, even when they agree. Format evidence as `"<quote A>" vs "<quote B>"`.

## Angle: scope

Read `code-plan.md`, `specs/**`, `tickets/**`. Check the work is bounded and possible:

1. A Ticket implements behavior its parent Spec does not require.
2. A Spec exceeds its Feature's boundary in the Code Plan.
3. A blocked-by edge is missing, extra, or targets a ticket that cannot finish.
4. The Feature or Ticket graph has a cycle.
5. A constraint makes a Spec infeasible, for example depending on a service the project lacks.
6. A Ticket spans several Features or is not demoable alone.
7. A Ticket has no observable behavior of its own.
8. A Spec depends on a Feature the Code Plan does not declare.

Add `checked: {tickets, specs, edges}` and per-ticket sizes you judged (scope, layers touched, demoability), even when none are wrong. Distinguish "outside the Spec" from "not in the Code Plan"; they need different fixes.
