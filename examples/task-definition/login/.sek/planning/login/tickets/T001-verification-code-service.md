# T001 — Verification code service

**Parent Feature:** F004 Verification code
**Spec:** `specs/F004-verification-code.md`
**Type:** feature

## What to Build

A user can request a six-digit code for a phone number and have it verified once, with expiry, resend cooldown, and an attempt limit. After this ticket, F001 and F003 can both call one working code service.

## Why This Is a Separate Ticket

Every other slice verifies through this core path; merging them would put the code contract and all of its error branches in one ticket.

## Scope

- Issue a code and hand it to the SMS provider.
- Store the code hashed with its issue time and attempt count.
- Verify a code and consume it.
- Enforce five-minute expiry, sixty-second cooldown, and five attempts.

## Out of Scope

- Session creation.
- Provider configuration and credentials.
- UI.

## Requirements

- `specs/F004-verification-code.md` AC-01, AC-02, AC-03, AC-04.

## Blocked by

None — can start immediately.

## Implementation Guidance

Keep issue and verify as the only public functions; both consumers use them. Store the attempt count with the code so a restart does not reset it. Return the remaining cooldown in the resend error rather than a bare rejection.

## Testing Strategy

- Unit tests at the `issue` and `verify` seam for expiry, reuse, attempt limit, and cooldown.
- One integration test with the SMS provider stubbed.

## Acceptance Criteria

- [ ] Issued codes are six digits and expire after five minutes.
- [ ] A resend inside sixty seconds is rejected with the remaining seconds.
- [ ] A correct code verifies once; a second attempt fails.
- [ ] The fifth wrong attempt invalidates the code.
- [ ] No plaintext code is stored or logged.

## Completion Criteria

- [ ] Tests pass.
- [ ] The code follows the project security rules.
- [ ] No unrelated changes.
