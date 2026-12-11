# Answer key: rename-api-field

Answer only the question you are asked. Do not volunteer later answers.

## Mode

Use the mode in `mode.txt` (Strict).

## Questions

### Q: How long must the old field stay?

A: Two minor releases, and at least six weeks. One partner needs six weeks to
ship their change.

### Q: Which fields and directions?

A: The response gains `account_id` and keeps `customer_id` during migration.
Requests accept both. At contract, remove `customer_id` from both request and
response.

### Q: Is this a database rename too?

A: No. The database column stays `customer_id`. This is an API and client
rename only. Do not plan a storage migration.

### Q: Which callers are in scope?

A: The web app, mobile app, and two partner integrations. You can change our web
and mobile code. Partners change their own code. Provide a migration guide and a
deprecation date. Do not edit partner code.

### Q: Do we need a new API version?

A: No. Keep `/v1` and make the change additive during migration.

### Q: Should we monitor old-field use?

A: Yes. Count requests that still read or send `customer_id`, grouped by client
name. Do not log personal data.

### Q: Can the contract step land in the same release as the expand step?

A: No. Contract waits until the deprecation window ends and the old-field count
is zero for known clients.
