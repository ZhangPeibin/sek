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
   - In Scope, start each story mapping with its number from the declared Spec’s User Stories, e.g. `Story 1 — <behavior>`. Repeat for each story served. Include any reason this slice must stand alone. Name the boundary in Out of Scope.
   - Keep `None` for unblocked tickets. Otherwise replace it with one `- TNNN — <reason>` per prerequisite that must complete first.
   - In Acceptance Criteria, write each covered ID once as `- [ ] AC-01`. Keep the wording and demonstration in the declared Spec. Put reasoned exclusions in Out of Scope, one per line, e.g. `- Excluded: AC-03 — <reason>` or `- Excluded: Story 2 — <reason>`.
   - Every user story and `AC-NN` maps to a ticket or a reasoned exclusion.
   - Order work along the graph from the unblocked frontier.
   - Give ticket-specific steps and expected observations at the agreed test seams. Ask before adding a seam.
2. Run the producing-stage loop in `SKILL.md` for `references/verify/tickets.md`; start one verifier per Spec and its tickets.

### Wide refactor exception

A codebase-wide mechanical change cannot land green as one slice; use expand-contract:

1. Expand: add the new form beside the old.
2. Migrate call sites in batches sized by blast radius, each blocked by the expand.
3. Contract: delete the old form once no caller remains, blocked by every migrate batch.

When reading older tickets, take IDs from Requirements and keep their full checkboxes and progress intact. Resolve IDs only in the declared Spec’s Acceptance Criteria. For any edit to approved artifacts, including checkbox changes, follow `references/change-proposal.md` and obtain an explicit user decision first.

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
