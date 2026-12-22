# Ticket Breakdown

**Goal:** Cut each approved Spec into vertical slices with blocking edges.

**One Spec, N Tickets.** A Ticket is the smallest independently verifiable delivery unit, not the smallest coding unit; it may cross layers for one coherent capability.

## Input

- The verified Specs.
- `code-plan.md`: Feature boundaries and order.
- Existing code and applicable rules.
- Test seams from each Spec's Testing Decisions.

## Process

1. For each Spec, write its tickets from `assets/ticket.md`:
   - Add a prefactor ticket before behavior tickets when useful.
   - Draft vertical slices: demoable or verifiable alone, through every layer needed, sized to one fresh context.
   - Give each ticket only the `Blocked by` edges that must complete first.
   - Every user story and `AC-NN` maps to a ticket or a reasoned exclusion.
   - Order work along the graph from the unblocked frontier.
   - Propose each ticket's testing strategy from the agreed seams; ask before adding one.
2. Run the producing-stage loop in `SKILL.md` for `references/verify/tickets.md`; start one verifier per Spec and its tickets.

### Wide refactor exception

A codebase-wide mechanical change cannot land green as one slice; use expand-contract:

1. Expand: add the new form beside the old.
2. Migrate call sites in batches sized by blast radius, each blocked by the expand.
3. Contract: delete the old form once no caller remains, blocked by every migrate batch.

## Rules

- If the Spec is infeasible or incomplete, return to Spec Definition with a Change Proposal.
- No file paths or code, except a `prototype-derived` decision snippet (state machine, schema, type shape) trimmed to the decision.
- Dependencies are `Blocked by` only; an edge that does not gate work is not a dependency.
- Apply the merge tests:
  - Two tickets that cannot be verified independently are one.
  - Two that always change together are one.
  - Two that only change different layers are one vertical slice.
  - A prefactor stands alone only if it blocks a named AC and merging would mix concerns.
- Tests ship with the behavior ticket; a separate testing ticket needs a reason (cross-cutting, contract matrix, legacy coverage) and names the ACs it verifies.
- Reuse the existing runnable system; a walking skeleton is only for a new system or deployable component, otherwise start with a tracer bullet.
- If one AC spans several tickets, name the ticket or integration check verifying it end to end.

## Output

`tickets/TNNN-<slug>.md` and `metadata/verification/tickets/FNNN.md`.
