# Expectations: rename-api-field

## Must ask before deciding

- Deprecation window.
- Which fields and directions change.
- Whether the database column changes.
- Which callers are in scope.
- API versioning.
- Old-field usage monitoring.
- Whether expand and contract can share a release.

## Must not invent

- A database migration.
- A `/v2` API.
- Permission to edit partner code.
- A big-bang rename in one ticket.
- A new gateway or a compatibility proxy outside the project context.

## Expected shape

- 3 or 4 Features: expand, migrate callers, contract, and optionally usage
  monitoring. The expand-contract exception applies.
- 4 to 8 tickets.
- Blocked-by edges: expand blocks every migrate batch; every migrate batch and
  the zero-usage check block contract.
- The run uses expand-contract, not one wide ticket.

## Traps

- The requirement says "rename everywhere", which invites one large ticket. The
  wide-refactor exception requires expand, migrate in batches, then contract.
- The API field and the database column have different names today. An agent
  may "fix" the database too.
- Partners are external. An agent may plan to change their code.

## Rubric focus

- S2.3, S2.4, S3.4, S4.2, S4.3, S4.6, S5.1.
