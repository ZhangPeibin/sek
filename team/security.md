# Security Rules

## Purpose

Prevent the common ways teams leak data and grant access they did not intend. Most incidents come from a small set of mistakes: a committed secret, a missing authorization check, or unvalidated input passed to a query or a shell.

## Scope

Applies to all code and configuration in every repository and service the team owns. Security rules override other team and project rules. Project-specific security requirements, such as a regulated data class, are added in the project repository and never weaken these rules.

## Principles

- Treat all input from outside the trust boundary as untrusted.
- Grant the least access needed.
- Keep secrets out of source control, logs, and error messages.
- Prefer a well-maintained library over hand-written security code.

## Rules

### Secrets and credentials

1. Never hard-code secrets, tokens, passwords, API keys, private keys, or connection strings.
2. Never commit `.env` files, credential files, or local secrets. Commit a `.env.example` with placeholder values, and keep the real `.env` in `.gitignore`.
3. Load secrets from environment variables or a secret manager, not from a file that is committed.
4. If a secret is committed, treat it as compromised: rotate it first, then remove it from history. Removing the file in a later commit does not undo the exposure.
5. Do not log secrets, tokens, passwords, card numbers, personal identifiers, or full authorization headers, even at debug level. Redact sensitive fields.
6. Do not put credentials in URLs or query strings, because URLs end up in logs and browser history.
7. Scope a key to the permissions the service needs. Do not use an admin key where a read-only key is enough.

### Input and output

8. Validate input at the trust boundary: request handlers, message consumers, CLI arguments, and file parsers. Do not rely on the client to validate.
9. Validate type, range, length, and format, and reject unknown or extra fields when the contract allows it.
10. Use parameterized queries or bound parameters. Never concatenate input into SQL, NoSQL, ORM, shell, LDAP, or path strings.
11. Prefer an API that takes arguments as data over one that parses a string.
12. Encode output for its context (HTML, JSON, URL) when the framework does not do it automatically.

### Authentication and authorization

13. Check authorization on the server for every protected action. Hiding a button in the UI is not access control.
14. Verify ownership or permission for the specific record, not only that the user is logged in. Do not trust client-supplied user IDs, roles, or permissions.
15. Verify a token's signature, issuer, audience, and expiry before trusting it. Do not decode a token and use its claims without verification.
16. Use the platform's standard authentication mechanism. Do not write custom password hashing or session handling.
17. Return consistent, non-enumerating errors on login and auth endpoints when appropriate.

### Logging and errors

18. Log what happened, not the secret involved.
19. Keep error messages useful to operators but vague to external callers on public endpoints. Do not expose stack traces, internal paths, or database errors to clients.

### Dependencies

20. Do not add a dependency without a clear reason and a check that it is maintained and widely used.
21. Pin dependency versions and commit the lockfile.
22. Address high-severity vulnerability scan findings before release; fix or record each one.
23. Remove dependencies that are no longer used.

### Security-sensitive changes

24. A change to authentication, authorization, cryptography, secret handling, or input parsing must be clearly marked in the pull request, and the agent blocks automatic merge until a human records a security review.
25. Such a change needs tests for the denied and failure cases, not only the success path: the user without permission, the malformed token, the invalid input.
26. Never disable a security check to make a test or a setup pass. Fix the test or the setup.

## Examples

Parameterized query, correct:

```sql
SELECT id, email FROM users WHERE id = $1
```

String-concatenated query, incorrect:

```text
"SELECT id, email FROM users WHERE id = " + userInput
```

Authorization that checks ownership, correct:

```go
if order.UserID != currentUser.ID {
    return ErrForbidden
}
```

Authorization that only checks login, incorrect:

```text
if currentUser == nil { return ErrUnauthorized }
// proceeds without checking that currentUser owns the order
```

## Common Mistakes

- A secret in a config file that "is only for staging".
- Trusting a client-supplied role or user ID.
- Logging a whole request object that contains an authorization header.
- Disabling TLS verification to get past a local error.
- String-concatenated queries.
- Different error messages that allow user enumeration.
- Using a dependency with no recent releases because it was the first search result.
