# Technical Selection - Requirements Discussion

**Status:** analyzing
**Release:** v0.8
**Feature:** technical-selection

## Problem

When a developer asks a coding agent "how should we build X", the agent usually
answers with one route and states it confidently. The developer cannot tell
whether the route was compared against anything, and the alternatives and their
trade-offs are never shown.

The requirement is one skill that reads the codebase and returns a technical
proposal: a few implementation routes, their trade-offs against the real
constraints, and one recommendation.

## What It Does

1. Take the user's goal.
2. Read the codebase: structure, dependencies, existing patterns, test setup, and
   the rules in `.sek/rules/` when present.
3. Compare two to four implementation routes.
4. Return one proposal in chat: constraints, routes, trade-offs, recommendation.

## Output Shape

| Part | Content |
|---|---|
| Goal | The goal in one sentence |
| Constraints | Repository facts that limit the choice, each with its source |
| Routes | Two to four routes, each with cost, risk, and reversibility |
| Recommendation | The chosen route and the reason that decides it |

The result is self-contained and can be copied somewhere else. No file is written.

## Scope

### In Scope

- Compare implementation routes for a stated goal.
- Ground every trade-off in something visible in the repository.
- Recommend one route.
- Work in any project, with or without SEK rules installed.

### Out of Scope

- Writing product code.
- Requirement clarification. If the goal is too vague to compare routes, say what
  is missing and stop.
- Specs, tickets, or any planning artifact.
- Persisting the proposal to a file.
- A mandatory approval step.

## Edge Cases

- Goal too vague: stop and name the missing fact.
- Only one viable route: say so, without inventing alternatives.
- Every route is unacceptable: say so and recommend reframing the goal.
- Existing ADR or code already fixes the choice: cite it and stop.
- A trade-off depends on an unmeasured claim: label it unverified.
- All routes violate a team rule: report the conflict instead of recommending one.

## Decisions

- **Standalone skill.** It has nothing to do with `task-definition` or any other
  workflow. The user confirmed this on 2026-12-13.
- **Name is `tech-select`.** The user asked for a short `tech-` name on
  2026-12-14.
- **It reads the codebase.** A proposal built from the goal sentence alone is not
  acceptable.
- **It only proposes.** No code, no tickets, no requirement analysis.
- **Chat output only.** No artifact, no new directory.
- **One pass.** The skill returns the proposal and stops. It does not wait for
  approval.
- **Release is v0.8.** Chosen to follow `v0.7/skill-benchmark`.

## Open Questions

- **Trigger coverage.** Problem: the description must fire on "how should we
  build", "which approach", and Chinese equivalents, without firing on review or
  debugging. Options: adjust the description, add a slash command, or both. Next
  step: test with the eval prompts.
- **Route count.** Options: keep two to four, cap at three, or let the number
  follow the real constraints. Next step: decide in the PRD.
- **How much to read.** Options: only the files the goal touches, or the whole
  module and its tests. Next step: decide with the skill draft.

## Evidence

- `README.md` lists six skills. None of them produces a technical proposal.
- The user confirmed on 2026-12-13 that the skill reads the codebase and outputs
  only the proposal.

## Session Log

### 2026-12-13

The user opened the discussion with the intent to compare implementation routes
and record trade-offs, constraints, and the final decision. The first draft tied
the skill to `task-definition` and added a decision checkpoint. The user rejected
both: the skill is standalone, unrelated to `task-definition`, and only outputs a
technical proposal. This document is trimmed to that scope. Status stays
`analyzing`.
