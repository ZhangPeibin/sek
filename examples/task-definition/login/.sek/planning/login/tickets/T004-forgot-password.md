# T004 — Forgot password

**Parent Feature:** F003 Forgot password
**Spec:** `specs/F003-forgot-password.md`
**Type:** feature

## What to Build

A user proves the phone with a code and sets a new password. The old password and every existing session stop working.

## Why This Is a Separate Ticket

The outcome is reset, not sign-in, and it is the only slice that invalidates existing sessions; merging it into phone login would hide that post-condition.

## Scope

- Verify the code through the T001 service.
- Validate and store the new password.
- Invalidate existing sessions.
- Generic failure for an unknown phone or a bad code.

## Out of Scope

- Issuing codes.
- Email reset.
- Notifying the user by email.

## Requirements

- `specs/F003-forgot-password.md` AC-01, AC-02, AC-03.

## Blocked by

- T001 — the reset path verifies codes through the service it delivers.

## Implementation Guidance

Consume the code before storing the new password so a retry cannot reuse it. Reuse the registration password policy. Invalidate sessions in the same transaction as the password update.

## Testing Strategy

- Endpoint tests: success, policy failure, wrong code, unknown phone, reused code.
- One test that the old password and an existing session both fail after a reset.

## Acceptance Criteria

- [ ] A valid phone and code allow a password change.
- [ ] A password that fails the policy is rejected and the old password still works.
- [ ] After a reset, the old password and all existing sessions fail.

## Completion Criteria

- [ ] Tests pass.
- [ ] The password policy is reused, not reimplemented.
- [ ] No unrelated changes.
