# Stage 4 — Ticket Breakdown

**Goal:** How to build. Cut each approved Spec into vertical slices with blocking edges.

**One Spec, N Tickets.** A Ticket is a development unit, not a TODO.

A Ticket is the smallest independently verifiable delivery unit, not the smallest coding unit. It may touch several files, modules, or layers when they deliver one coherent capability.

## Input

- Approved Specs. Verify each approval hash before using it.
- `code-plan.md` for Feature boundaries and order.
- Project context, the existing code, and the rules.
- The test seams recorded in each Spec's Testing Decisions.

## Process

For each approved Spec:

1. Read the Spec and its acceptance criteria.
2. Look for prefactoring that makes the implementation easier. Do it as its own ticket before the behaviour tickets.
3. Draft vertical slices. Each slice:
   - cuts through every layer it needs, not one layer,
   - is demoable or verifiable on its own,
   - fits one fresh context window.
4. Give each ticket its blocking edges: the tickets that must complete first, and nothing else.
5. Build the coverage map: every user story and every `AC-NN` maps to at least one ticket, or to an explicit exclusion with a reason.
6. Check the ticket graph is acyclic and every blocked-by names a real ticket.
7. Decide the order by following the graph from the unblocked frontier.
8. Propose a testing strategy per ticket, reusing the agreed seams. Do not introduce a new seam without asking.
9. Quiz the user before writing files: is the granularity right, are the edges right, should anything merge or split?
10. Write the tickets from `assets/ticket.md`.
11. Run the quality and handoff checks, then get approval for the ticket set and record it.

### Wide refactor exception

A mechanical change across the whole codebase cannot land green as one vertical slice. Use expand-contract:

1. Expand: add the new form beside the old.
2. Migrate call sites in batches sized by blast radius, each batch blocked by the expand.
3. Contract: delete the old form once no caller remains, blocked by every migrate batch.

## Rules

- Never change approved behaviour through a Ticket. If the Spec is infeasible or incomplete, raise a Change Proposal and return to Stage 3.
- Dependencies are `Blocked by` only. There is no required/optional split: an edge that does not gate is not a dependency.
- No file paths and no code snippets, except a decision-encoding snippet from a prototype.
- A ticket that cannot be demoed alone is too coarse. Split it.
- Splitting one small change into several tickets to look thorough is also wrong.

Before writing a ticket, apply these merge tests:

- Two tickets that cannot be verified independently are one ticket.
- Two tickets that always change together are one ticket.
- One ticket that changes only a layer and another that changes only a different layer are one vertical slice.
- A prefactor ticket exists alone only when it blocks a named AC and merging it would mix two concerns. Name the AC in the ticket.

Three more constraints:

- Tests ship with the behaviour ticket. A separate testing ticket is allowed only for cross-cutting verification, a contract matrix, or legacy coverage, and it names the ACs it verifies.
- Reuse the project's existing runnable system. Create a walking skeleton only for a new system or a new deployable component; a feature in an existing system starts with a tracer bullet.
- If one AC maps to several tickets, name the ticket or integration check that verifies the AC end to end. Coverage without a verification owner is not coverage.

## Quality check

- Every user story and acceptance criterion is covered or explicitly excluded.
- Every ticket has a type and a one-line reason it exists separately.
- No two tickets fail the merge tests: independent verification, always change together, layer-only split.
- A prefactor ticket names the AC it unblocks.
- A separate testing, migration, or foundation ticket names why it cannot ship with a behaviour ticket.
- Every ticket is a vertical slice, demoable, and scoped to one context window.
- Blocked-by edges are complete and correct.
- No cycle.
- No ticket outside its parent Spec.
- Ticket acceptance criteria agree with the Spec.
- The testing strategy can verify the behaviour.

## Handoff criteria

1. Every Feature has tickets.
2. Every important Spec requirement has a ticket or a recorded handling decision.
3. The dependency graph is acyclic.
4. Ticket acceptance criteria match the Spec.
5. No unapproved business change.
6. In Strict mode, the user approved the ticket set.

## Output

`tickets/TNNN-<slug>.md` from `assets/ticket.md`.
