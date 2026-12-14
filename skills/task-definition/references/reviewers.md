# Reviewers

Final Check runs three independent reviewers in fresh contexts, or one fresh-context reviewer for a plan with at most one Spec and three Tickets. Each receives this shared section and only its own angle section below.

## Shared rules

- Read only your angle's artifact slice, never the conversation, the plan's history, or another reviewer's findings.
- Cite the artifact and section for every claim. For a contradiction, quote both sides.
- Do not propose a severity. The synthesizer assigns it.
- Do not edit anything.
- Fill your checklist and counts even when you find nothing. An empty checklist means the pass did not finish.

## High signal only

Report a finding only when you can point at the passage and say what breaks. Do not report:

- wording you would have written differently when the meaning is unchanged,
- a detail another artifact already states correctly,
- a preference with no behavioral consequence,
- the same point restated under a second heading.

A false finding costs a review round and a rewrite. When unsure, record it as checked and clean and move on.

## Output (all reviewers)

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

Read: `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.

Check whether the chain is connected.

1. Every Known Requirement maps to at least one Feature.
2. Every Feature has exactly one Spec.
3. Every Spec covers its Feature's requirements.
4. Every Ticket satisfies part of its parent Spec.
5. Every user story and every `AC-NN` maps to at least one Ticket, or has an explicit exclusion.
6. No orphan Feature, Spec, or Ticket exists in the reverse direction.

Add `checked: {requirements, features, specs, tickets}` and a `coverage_matrix` with one row per requirement: `- requirement: REQ-001`, `features: [...]`, `specs: [...]`, `tickets: [...]`. Fill the matrix even when nothing is wrong. It is the proof of work.

## Angle: contradiction

Read: `requirement-brief.md`, `code-plan.md`, `specs/**`.

Check whether the documents agree.

1. Two Specs define the same behavior differently.
2. A Spec contradicts a Confirmed Decision in the Requirement Brief.
3. The Code Plan introduces behavior that no requirement or confirmed decision supports.
4. A Spec's acceptance criteria contradict its Tickets' acceptance criteria.
5. The Code Plan's Global Constraints conflict with a Spec's required behavior.
6. The same term carries different meanings in different artifacts.
7. A blocking Open Question is still open at Development Ready.

Add `checked: {pairs_compared, confirmed_decisions, open_questions}` and list the pairs compared, even when they agree. Format evidence as `"<quote A>" vs "<quote B>"`.

## Angle: scope

Read: `code-plan.md`, `specs/**`, `tickets/**`.

Check whether the work is bounded and possible.

1. A Ticket implements behavior its parent Spec does not require.
2. A Spec exceeds the one-line boundary its Feature has in the Code Plan.
3. A blocked-by edge is missing, extra, or points at a ticket that cannot finish.
4. The Feature or Ticket graph contains a cycle.
5. A constraint makes a Spec infeasible, for example a dependency on a service the project does not have.
6. A Ticket spans several Features or cannot be demoed on its own.
7. A Ticket is so small that it has no observable behavior of its own.
8. A Spec depends on another Feature that the Code Plan does not declare.

Add `checked: {tickets, specs, edges}` and the sizes you judged for each ticket (scope, layers touched, demoability), even when none are wrong. Distinguish "outside the Spec" from "not in the Code Plan". They need different fixes.
