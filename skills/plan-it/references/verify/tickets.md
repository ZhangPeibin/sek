# Tickets Gate

Read each ID checkbox under Acceptance Criteria against that ticket’s declared Spec. For older tickets use Requirements for IDs and check the full acceptance text for contradictions. Match the parent Feature and read the outcome and demonstration from that Spec’s Acceptance Criteria. Report the ticket, Spec and invalid reference if lookup fails. Never substitute another Spec’s matching number or rewrite the ticket.

## Questions

1. Every ticket names the right parent Feature and Spec.
2. Every Spec story and acceptance criterion is covered by at least one ticket or an explicit reasoned exclusion. Use the script’s per-Spec rows to locate references, then independently verify the behavior and reasons, including any older prose-only mappings.
3. No ticket claims an acceptance criterion its Spec does not define.
4. Every `Blocked by` in this group names a real ticket, the group graph is acyclic, and the frontier can start. The script checks edges to other Features; do not fail the group for a ticket you cannot see.
5. Each ticket is a vertical slice: demoable alone, cutting through every layer it needs, and small enough for one fresh context.
6. The merge tests hold; a prefactor, testing, migration, or foundation ticket names the condition that lets it stand alone.
7. The testing strategy can verify the behavior and reuses the agreed seams.
8. No ticket implements behavior outside its Spec.

## Counts

Report `tickets`, `criteria`, `covered`, `excluded`, and `edges`.
