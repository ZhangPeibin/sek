# Tickets Gate

**Input:** one Spec and every ticket whose `**Spec:**` names it.

Read `protocol.md` first. The orchestrator gives you the record path.

## Questions

1. Every ticket names the right parent Feature and Spec.
2. Every Spec acceptance criterion is covered by at least one ticket, or has an explicit exclusion with a reason.
3. No ticket claims an acceptance criterion that its Spec does not define.
4. Every `Blocked by` inside this group names a real ticket, the graph inside the group is acyclic, and the order lets the frontier start. The script checks edges to other Features; do not fail the group because you cannot see that ticket.
5. Each ticket is a vertical slice: demoable on its own, cutting through every layer it needs, and small enough for one fresh context.
6. The merge tests hold. A prefactor, testing, migration, or foundation ticket names the condition that lets it stand alone.
7. The testing strategy can verify the behavior and reuses the agreed seams.
8. No ticket implements behavior outside its Spec.

## Counts

Report `tickets`, `criteria`, `covered`, `excluded`, and `edges`. A ticket set with no checked count is not verified.
