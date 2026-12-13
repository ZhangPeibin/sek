# Ticket Breakdown

**Goal:** How to build. Cut each approved Spec into vertical slices with blocking edges.

**One Spec, N Tickets.** A Ticket is a development unit, not a TODO. It is the smallest independently verifiable delivery unit, not the smallest coding unit. It may touch several files, modules, or layers when they deliver one coherent capability.

## Input

- Approved Specs. Verify each approval hash before use.
- `code-plan.md` for Feature boundaries and order.
- The existing code and the applicable rules.
- The test seams recorded in each Spec's Testing Decisions.

## Process

For each approved Spec:

1. Read the Spec and its acceptance criteria.
2. If prefactoring makes the implementation easier, make it a separate ticket before the behavior tickets.
3. Draft vertical slices. Each slice:
   - cuts through every layer it needs, not one layer,
   - is demoable or verifiable on its own,
   - fits one fresh context window.
4. Give each ticket its blocking edges: the tickets that must complete first, and nothing else.
5. Build the coverage map. Every user story and every `AC-NN` maps to at least one ticket, or to an explicit exclusion with a reason.
6. Check that the ticket graph is acyclic and every `Blocked by` names a real ticket.
7. Order the work by following the graph from the unblocked frontier.
8. Propose a testing strategy per ticket, reusing the agreed seams. Do not introduce a new seam without asking.
9. Before writing files, ask the user: is the granularity right, are the edges right, should anything merge or split?
10. Write the tickets from `assets/ticket.md`. After each one, run `python3 scripts/check_plan.py --ticket TNNN <workspace>` from the skill directory and fix it before writing the next.
11. After the set is written, run `python3 scripts/check_plan.py <workspace>` for criterion coverage, blocking edges, and cycles.
12. For each Spec, spawn one subagent with `references/verify-set.md`, that Spec, and its tickets. It must not see this conversation. Write its output to `metadata/verification/FNNN.md`. Fix blocking findings, then rerun `check_plan.py` and the verifier for that Spec.
13. Run the Gate, show the ticket set with both check outputs, get approval, and record it.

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

- Every user story and acceptance criterion is covered or explicitly excluded, and `scripts/check_plan.py` passes.
- Every Spec has `metadata/verification/FNNN.md` with `verdict: pass` and no blocking finding.
- Every Feature has tickets. Every important Spec requirement has a ticket or a recorded handling decision.
- Every ticket has a type and a one-line reason it exists separately.
- No two tickets fail the merge tests. A prefactor names the AC it unblocks. A separate testing, migration, or foundation ticket names why it cannot ship with a behavior ticket.
- Every ticket is a vertical slice, demoable, and scoped to one context window.
- Blocked-by edges are complete and correct. The graph has no cycle.
- No ticket sits outside its parent Spec. Ticket acceptance criteria agree with the Spec.
- The testing strategy can verify the behavior.
- In Strict mode, the user approved the ticket set.

## Output

- `tickets/TNNN-<slug>.md` from `assets/ticket.md`.
- `metadata/verification/FNNN.md` per Spec, from the set verifier.
