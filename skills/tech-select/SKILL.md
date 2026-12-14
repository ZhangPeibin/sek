---
name: tech-select
description: Compare implementation routes for a stated goal and return one technical proposal grounded in the repository. Use when the user asks how to build something, which approach, library, pattern, or architecture to use, wants a technical proposal, design comparison, or options before implementation, or asks "what are our options" or "how would you build this", even if they do not use the words technical proposal.
---

# Technical Selection

Take the user's goal, read the codebase, and return a proposal that compares real
implementation routes. The proposal is the deliverable. Do not write code.

## When to use

Use this skill when the user wants a technical direction before implementation:

- "How should we build X?"
- "Which approach should we take?"
- "Compare these options."
- "What library or pattern fits here?"
- "Give me a technical proposal for X."

Do not use it to review existing code, debug a failure, clarify requirements, or
implement. When the goal is too vague to compare routes, say which fact is missing
and stop.

## Process

1. Restate the goal in one sentence. If you cannot, ask for the missing fact instead
   of guessing.
2. Read the codebase before proposing anything. Enough to name the real constraints:
   entry points, module boundaries, dependency manifest, existing patterns, tests,
   and the rules under `.sek/rules/` when they exist.
3. List the constraints that actually limit the choice, each with its source. A
   constraint you cannot point at is not a constraint.
4. Generate two to four routes that work with the project as it is. Do not propose a
   rewrite when a local change fits.
5. Compare the routes on effort, risk, reversibility, and fit with the existing code.
   Say what each route costs, not what it promises.
6. Recommend one route and name the reason that decides it.
7. State what evidence or constraint would change the recommendation.

## Output format

Use this structure, in this order:

```markdown
**Goal:** <one sentence>

**Constraints**
- <fact that limits the choice> (<file, dependency, rule, or existing pattern>)

**Routes**

| Route | Approach | Cost | Risk | Reversibility |
|---|---|---|---|---|
| A | <how it works> | <effort and upkeep> | <what can go wrong> | <easy or hard to undo> |

**Recommendation:** Route <X>. <the reason that decides it, in one or two sentences>.

**Flip condition:** <the evidence or constraint that would change this recommendation>.
```

## Rules

- A route that weakens security, validation, or authorization to meet the goal is
  not an option.
- Do not invent alternatives to fill the table. One viable route is a valid answer;
  say so and give its trade-off.
- Ground every trade-off in something visible in the repository. Label any claim you
  cannot verify, such as performance or cost, as unverified.
- If every route is unacceptable, say so and recommend reframing the goal.
- If an ADR or existing code already fixes the choice, cite it instead of reopening
  the decision.
- Write no product code and create no files. The proposal lives in the conversation.
- Return in one pass. Do not ask for approval or wait for a selection.

## Self-check

- The goal is restated in one sentence.
- Each constraint names its source.
- The table has two to four routes, or the answer explains why fewer exist.
- The recommendation names the deciding reason.
- The flip condition is concrete.
- No code was written and no file was created.
