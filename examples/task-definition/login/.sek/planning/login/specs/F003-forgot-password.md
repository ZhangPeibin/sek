# Feature Spec F003: Forgot password

**Feature:** F003
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

A user who forgot the password cannot recover the account without support.

## Goal

Let a user set a new password after proving control of the registered phone with a code.

## Scope

- Accept a phone number and a code.
- Verify the code through F004.
- Accept and store a new password.
- Invalidate existing sessions.

## Out of Scope

- Email-based reset.
- Account recovery without a phone.
- Issuing codes. That is F004.

## User Stories

1. As an end user, I want to reset my password with my phone, so that I regain access on my own.

## Functional Requirements

- A valid phone and code allow one password change.
- The new password meets the policy enforced at registration.
- A successful reset invalidates every session for that account.
- The generic failure response is the same for an unknown phone and a wrong code.

## Business Rules

- The reset code is single-use.
- The new password is hashed with the same helper as registration.
- The old password stops working immediately.

## State Transitions

- `anonymous` --valid code--> `reset-allowed`
- `reset-allowed` --new password--> `done`
- `reset-allowed` --code used or expired--> `anonymous`

## Error Handling

- Wrong or expired code: generic failure.
- Password fails the policy: reject and name the failed rule.
- Storage failure: return a retryable error; the old password stays valid.

## Edge Cases

- A second reset with the same code fails.
- A reset for an unknown phone returns the generic failure.
- Resetting does not reveal whether the phone has an account.

## Acceptance Criteria

- **AC-01**: A valid phone and code allow setting a new password.
- **AC-02**: A new password that fails the policy is rejected and the old password still works.
- **AC-03**: After a successful reset, the old password and all existing sessions stop working.

## Testing Decisions

- Seam: the reset endpoint, with the code service stubbed.
- Why: it is the contract the client uses and the only path that touches both code and password storage.
- Prior art: the existing registration password tests.

## Dependencies

- F004, for code verification.

## Open Questions

- Should a reset notification be sent to the email address? Not required by the source.
