# Project context: Workspaces

Workspaces is a multi-tenant Go service.

- Go 1.23, PostgreSQL, chi router.
- Existing packages: `workspace`, `membership`, `audit`, `mailer`.
- The `audit` package appends immutable entries for workspace events.
- The `mailer` package sends transactional email and records delivery status.
- Roles today are owner, admin, editor, and viewer. Only owner and admin exist
  in the UI; the other two are planned.
- The membership table already has one role per member.
- Tests use the standard library and a PostgreSQL test container.

The imported engineering rules are under `.sek/rules/`.
