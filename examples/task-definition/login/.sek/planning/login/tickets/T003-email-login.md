# T003 — Email login

**Parent Feature:** F002 Email login
**Spec:** `specs/F002-email-login.md`
**Type:** feature

## What to Build

A user enters an email and password, and lands in an authenticated session. A wrong password and an unknown email look identical.

## Why This Is a Separate Ticket

It shares only the session with the phone path; the credential check and failure handling are different, and it can be verified without the code service.

## Scope

- The login endpoint for email and password.
- Password check through the project helper.
- Session creation on success.
- Generic failure for every rejection.

## Out of Scope

- Password reset.
- Email verification at sign-up.
- Account lockout.

## Requirements

- `specs/F002-email-login.md` AC-01, AC-02, AC-03.

## Blocked by

None — can start immediately.

## Implementation Guidance

Normalize the email before lookup. Compare with the password helper and never include the password in an error or a log. Keep the failure path identical to the phone path.

## Testing Strategy

- Endpoint tests: success, wrong password, unknown email, case and whitespace normalization.
- A log assertion that the password never appears.

## Acceptance Criteria

- [ ] A correct email and password create a session.
- [ ] A wrong password and an unknown email return the same response.
- [ ] No log line or error message contains the password.

## Completion Criteria

- [ ] Tests pass.
- [ ] The password helper is reused, not reimplemented.
- [ ] No unrelated changes.
