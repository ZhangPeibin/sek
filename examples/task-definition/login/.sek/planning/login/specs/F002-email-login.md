# Feature Spec F002: Email login

**Feature:** F002
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

A user who registered an email address cannot sign in with it.

## Goal

Sign a user in with an email address and a password.

## Scope

- Accept an email and a password.
- Check the password against the stored hash.
- Create a session on success.

## Out of Scope

- Password reset. That is F003.
- Email verification on sign-up.
- Phone login. That is F001.

## User Stories

1. As an end user, I want to sign in with my email and password, so that I can use the account I registered.

## Functional Requirements

- A correct email and password create a session.
- A wrong password and an unknown email return the same generic failure.
- The password is compared against the project's password hash, never stored or logged.

## Business Rules

- The response never reveals whether the email has an account.
- The gateway rate limit applies; the application adds no lockout in this release.

## State Transitions

- `anonymous` --correct credentials--> `authenticated`
- `anonymous` --wrong credentials--> `anonymous`

## Error Handling

- Wrong password or unknown email: generic "sign-in failed" response.
- Missing email or password: validation error that names the field.
- Password hash unavailable: fail closed, log the error without the password.

## Edge Cases

- Email matching is case-insensitive.
- Leading and trailing spaces in the email are ignored.

## Acceptance Criteria

- **AC-01**: A correct email and password create an authenticated session.
- **AC-02**: A wrong password and an unknown email return the same generic failure.
- **AC-03**: The password never appears in an error message or a log line.

## Testing Decisions

- Seam: the login endpoint.
- Why: it is the only surface the client uses.
- Prior art: the existing session endpoint tests.

## Dependencies

- None.

## Open Questions

- Should account lockout be added later? Tracked in the Requirement Brief; not blocking.
