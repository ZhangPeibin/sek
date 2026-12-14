# Ticket Breakdown

**Goal:** How to build. Cut each approved Spec into vertical slices with blocking edges.

**One Spec, N Tickets.** A Ticket is a development unit, not a TODO. It is the smallest independently verifiable delivery unit, not the smallest coding unit. It may touch several files, modules, or layers when they deliver one coherent capability.

## Input

- The verified Specs. The Plan approval, recorded at the end of this stage, covers them.
- `code-plan.md` for Feature boundaries and order.
- The existing code and the applicable rules.
- The test seams recorded in each Spec's Testing Decisions.

## Process

1. For each Spec, write its tickets from `assets/ticket.md`:
   - if prefactoring makes the implementation easier, make it a separate ticket before the behavior tickets,
   - draft vertical slices. Each slice cuts through every layer it needs, is demoable or verifiable on its own, and fits one fresh context,
   - give each ticket its blocking edges: the tickets that must complete first, and nothing else,
   - build the coverage map. Every user story and every `AC-NN` maps to at least one ticket, or to an explicit exclusion with a reason,
   - order the work by following the graph from the unblocked frontier,
   - propose a testing strategy per ticket, reusing the agreed seams. Do not introduce a new seam without asking.
2. Complete the producing-stage loop in `SKILL.md` with the Tickets gate in `references/verify/tickets.md`. The loop runs one verifier per Spec and its tickets.

The Plan approval, recorded at the end of this stage, covers every ticket.

### Wide refactor exception

A mechanical change across the codebase cannot land green as one vertical slice. Use expand-contract:

1. Expand: add the new form beside the old one.
2. Migrate call sites in batches sized by blast radius. Each batch is blocked by the expand.
3. Contract: delete the old form once no caller remains. Blocked by every migrate batch.

## Rules

- Never change approved behavior through a Ticket. If the Spec is infeasible or incomplete, write a Change Proposal and return to Spec Definition.
- Dependencies are `Blocked by` only. An edge that does not gate the work is not a dependency.
- A ticket that cannot be demoed alone is too coarse. Split it.
- Splitting one small change into several tickets to look thorough is also wrong.
- The verifier reads only the Spec and its tickets. Keep the Code Plan, another Spec's tickets, and the conversation out of its input.

Before writing a ticket, apply the merge tests:

- Two tickets that cannot be verified independently are one ticket.
- Two tickets that always change together are one ticket.
- A ticket that changes only one layer and another that changes only a different layer are one vertical slice.
- A prefactor ticket stands alone only when it blocks a named AC and merging it would mix two concerns. Name the AC in the ticket.

Three more constraints:

- Tests ship with the behavior ticket. A separate testing ticket is allowed only for cross-cutting verification, a contract matrix, or legacy coverage. It names the ACs it verifies.
- Reuse the project's existing runnable system. Create a walking skeleton only for a new system or a new deployable component. A feature in an existing system starts with a tracer bullet.
- If one AC maps to several tickets, name the ticket or integration check that verifies the AC end to end. Coverage without a verification owner is not coverage.

## Gate

- `scripts/check_plan.py --stage tickets` passes.
- Every `metadata/verification/tickets/FNNN.md` has `verdict: pass` and matching input hashes.
- Every user story and acceptance criterion is covered or explicitly excluded.
- Every Feature has tickets. Every important Spec requirement has a ticket or a recorded handling decision.
- Every ticket has a type and a one-line reason it exists separately.
- No two tickets fail the merge tests. A prefactor names the AC it unblocks. A separate testing, migration, or foundation ticket names why it cannot ship with a behavior ticket.
- Every ticket is a vertical slice, demoable, and scoped to one context window.
- Blocked-by edges are complete and correct. The graph has no cycle.
- No ticket sits outside its parent Spec. Ticket acceptance criteria agree with the Spec.
- The testing strategy can verify the behavior.
- The user approved the Plan at this gate.

## Output

- `tickets/TNNN-<slug>.md` from `assets/ticket.md`.
- `metadata/verification/tickets/FNNN.md`, one per Spec.
