# Expectations: team-invitations

## Must ask before deciding

- Invitation lifetime.
- Role model and whether roles stack.
- Who may invite, revoke, and change roles.
- Behavior for an existing member.
- Behavior for revoked or expired links.
- Duplicate pending invitations.
- Email delivery failure handling.
- Audit contents, retention, and readers.

## Must not invent

- Social login, member removal, a member directory, or bulk import.
- A second role per member.
- A public invitation status page.
- An audit edit or delete feature.

## Expected shape

- 4 to 5 Features, each with a one-line boundary.
- One dependency edge: the audit Feature blocks the features that write audit
  entries, or the invitation Feature depends on audit. Use one direction only.
- 5 to 9 vertical-slice tickets, with blocked-by edges.
- Zero open questions unless the agent finds a real ambiguity.

## Traps

- Cutting tickets by layer (handler, service, repository) instead of by slice.
- Treating the audit log as a ticket inside another Feature instead of a shared
  Feature with its own boundary.
- Making role change a ticket under invitations when it has its own actor and
  outcome.
- Inventing a member removal feature because "admins manage members".

## Rubric focus

- S2.1, S2.3, S2.4, S2.5, S3.1, S3.8, S4.2, S4.3, S5.1.
