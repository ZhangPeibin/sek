# Security Rules

## Purpose

Prevent the common ways teams leak data and grant access they did not intend. Most incidents come from a small set of mistakes: a committed secret, a missing authorization check, or unvalidated input passed to a query or a shell.

## Scope

Applies to every repository and service the team owns. Project-specific security requirements (for example a regulated data class) are added in the project repository and take precedence.

## Principles

- Treat all input from outside the trust boundary as untrusted.
- Grant the least access needed.
- Keep secrets out of source control, logs, and error messages.
- Prefer a well-maintained library over hand-written security code.

## Rules

### Secrets and credentials

1. Do not commit API keys, passwords, private keys, tokens, or connection strings to the repository.
2. Load secrets from environment variables or a secret manager, not from a file that is committed.
3. Commit a `.env.example` with placeholder values, and keep the real `.env` in `.gitignore`.
4. If a secret is committed, treat it as compromised. Rotate it first, then remove it from history. Removing the file in a later commit does not undo the exposure.
5. Do not print secrets, tokens, or full request headers in logs, even at debug level.
6. Scope a key to the permissions the service needs. Do not use an admin key where a read-only key is enough.

### Input validation

7. Validate input at the trust boundary: request handlers, message consumers, CLI arguments, and file parsers. Do not rely on the client to validate.
8. Validate type, range, length, and format. Reject unknown or extra fields when the contract allows it.
9. Do not build a file path, shell command, query, or template from unvalidated input.
10. Return a generic error to the caller and keep the detail in server-side logs. Do not return stack traces or database errors to users.

### Authorization and authentication

11. Check authorization on the server for every protected action. Hiding a button in the UI is not access control.
12. Check that the authenticated user may act on the specific resource, not only that the user is logged in. Verify ownership or role for the record being read or changed.
13. Verify a token's signature, issuer, audience, and expiry before trusting it. Do not decode a token and use its claims without verification.
14. Use the platform's standard authentication mechanism. Do not write custom password hashing or session handling.

### Data access

15. Use parameterized queries or an ORM's bound parameters. Never concatenate input into SQL, NoSQL, or ORM query strings.
16. Apply the same rule to other interpreters: shell commands, LDAP, and path lookups. Prefer an API that takes arguments as data over one that parses a string.
17. Encode output for its destination (HTML, JSON, URL) to prevent injection where the framework does not do it for you.

### Logging and errors

18. Log what happened, not the secret that was involved. Redact tokens, passwords, card numbers, and personal identifiers.
19. Do not include credentials in URLs, including query strings, because URLs end up in logs and browser history.
20. Keep error messages useful to operators and vague to attackers when the endpoint is public.

### Dependencies

21. Do not add a dependency without a reason and a check that it is maintained and widely used.
22. Pin dependency versions. Use the locked lockfile and commit it.
23. Run the dependency and vulnerability scan the project has configured, and fix or record high-severity findings before release.
24. Remove dependencies that are no longer used.

### Changes that touch security

25. A pull request that changes authentication, authorization, cryptography, secret handling, or input parsing needs a second reviewer with security context.
26. Such a change needs tests for the denied case, not only the allowed case: the user without permission, the malformed token, the rejected input.
27. Do not disable a security check to make a test pass. Fix the test or the setup.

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
- Using a dependency with no recent releases because it was the first search result.
- Returning a different error for "user not found" and "wrong password" on a login endpoint.
