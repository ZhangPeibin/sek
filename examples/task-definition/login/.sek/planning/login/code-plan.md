# Code Plan: Login page

**Workspace:** `.sek/planning/login/`
**Requirement:** REQ-001

## Goal

Deliver phone-code login, email-password login, and password reset, built on one shared verification-code service.

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | Phone login | Phone number plus SMS code only; no password | A user signs in with a phone |
| F002 | Email login | Email plus password only; no code | A user signs in with an email |
| F003 | Forgot password | Reset through a phone code; no email reset | A locked-out user recovers access |
| F004 | Verification code | Issue, deliver, and verify SMS codes; no session logic | A code can be requested and checked |

## Split Rationale

- **F001 Phone login**: separate from F002 because the credential, error paths, and rate limits differ.
- **F002 Email login**: shares the session with F001, but the inputs and failure handling differ.
- **F003 Forgot password**: different outcome (reset, not sign-in) and it invalidates existing sessions.
- **F004 Verification code**: a shared capability used by F001 and F003, with its own contract and tests.

## Feature Dependencies

```text
F004 ──> F001
F004 ──> F003
```

F002 has no dependency.

## Suggested Order

1. F004
2. F002
3. F001
4. F003

## Global Constraints

- Passwords are hashed with the project's vetted password helper; never store or log a plaintext password or code. Source: `rules/team/security.md`.
- Every slice ships with tests at the seam recorded in its Spec. Source: `rules/team/testing.md`.
- Authentication endpoints sit behind the existing gateway rate limit. Source: project architecture note in the repository README.

## Open Questions

- Lockout scope after repeated failures. Deferred; the gateway limit covers the first release.
