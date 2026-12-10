# Feature Spec F001: Phone login

**Feature:** F001
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

A user who registered a phone number cannot sign in with it.

## Goal

Sign a user in with a phone number and a valid SMS code.

## Scope

- Accept a phone number and a code.
- Verify the code through F004.
- Create a session on success.

## Out of Scope

- Issuing codes. That is F004.
- Password login. That is F002.
- Registration.

## User Stories

1. As an end user, I want to sign in with my phone and a code, so that I do not need a password.

## Functional Requirements

- A valid phone number and a correct, unexpired code create a session.
- Any failure returns one generic error and creates no session.
- A successful verification consumes the code.

## Business Rules

- The error never reveals whether the phone number has an account.
- A session is created only after the code is verified.

## State Transitions

- `anonymous` --valid code--> `authenticated`
- `anonymous` --invalid code--> `anonymous`

## Error Handling

- Wrong or expired code: generic "sign-in failed" response.
- Code already used: generic failure.
- Missing phone or code: validation error that names the field.

## Edge Cases

- The same code cannot sign in twice.
- An unknown phone number produces the same response as a wrong code.

## Acceptance Criteria

- **AC-01**: A valid phone and code create an authenticated session.
- **AC-02**: A wrong, expired, or reused code returns the generic failure and creates no session.
- **AC-03**: An unknown phone number returns the same response as a wrong code.

## Testing Decisions

- Seam: the login endpoint, with the code service stubbed at its public functions.
- Why: the endpoint is the contract F003 and the client both rely on.
- Prior art: the existing session endpoint tests.

## Dependencies

- F004, for code verification.

## Open Questions

- None.
