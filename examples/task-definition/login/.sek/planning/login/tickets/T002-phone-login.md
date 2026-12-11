# T002 — Phone login

**Parent Feature:** F001 Phone login
**Spec:** `specs/F001-phone-login.md`
**Type:** feature

## What to Build

A user enters a phone number and a code, and lands in an authenticated session. A wrong, expired, or reused code returns the same generic failure.

## Why This Is a Separate Ticket

It is the only slice that proves the phone path end to end; folding it into the code service would mix session behaviour with code issuance.

## Scope

- The login endpoint for phone and code.
- Verification through the T001 service.
- Session creation on success.
- Generic failure for every rejection.

## Out of Scope

- Issuing codes.
- Email login.
- Registration.

## Requirements

- `specs/F001-phone-login.md` AC-01, AC-02, AC-03.

## Blocked by

- T001 — the login path verifies codes through the service it delivers.

## Implementation Guidance

Call `verify` once and create the session only on success. Return the same message and status for an unknown phone, a wrong code, and an expired code.

## Testing Strategy

- Endpoint tests with the code service stubbed: success, wrong code, expired code, reused code, unknown phone.
- One end-to-end test through the real code service.

## Acceptance Criteria

- [ ] A valid phone and code create a session.
- [ ] Every failure returns the generic response and creates no session.
- [ ] An unknown phone and a wrong code are indistinguishable in the response.

## Completion Criteria

- [ ] Tests pass.
- [ ] The session follows the existing session module.
- [ ] No unrelated changes.
