# Project context: Console

Console is an internal Python admin application.

- Python 3.12, Django 5, PostgreSQL.
- The admin console is used by support, finance, and the data team.
- Authentication is Django session auth. Admin accounts are staff accounts.
- The user table stores name, email, phone, and a password hash.
- There is no existing bulk export endpoint.
- The data team currently receives database snapshots through a separate,
  audited process.
- The imported team rules include `security.md`. It forbids exporting
  credentials and personal identifiers without a security review, and requires
  least-privilege authorization.

The imported engineering rules are under `.sek/rules/`.
