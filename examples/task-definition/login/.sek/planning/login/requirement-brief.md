# Requirement REQ-001: Login page

**Workspace:** `.sek/planning/login/`
**Source:** `requirement.md`

## Problem

A user with an existing account has no way to sign in to the app.

## Business Goal

Let an account holder sign in and recover access without contacting support.

## Actors

- End user: signs in with a phone code or an email password, and resets a forgotten password.

## Known Requirements

- Sign in with a phone number and a six-digit SMS code.
- Sign in with an email address and a password.
- Reset a forgotten password with an SMS code sent to the phone.
- Codes expire after five minutes and can be resent after sixty seconds.

## Business Constraints

- A code is six digits.
- A code expires five minutes after it is issued.
- A new code may be requested sixty seconds after the previous one.
- Social login and phone registration are out of scope.

## Confirmed Decisions

- Phone login and password reset both use the SMS code.
- Email login uses a password, not a code.
- One account can hold both a phone number and an email address.

## Assumptions

- None recorded. The source states every requirement above.

## Open Questions

- Should repeated failed logins lock the account, the phone number, or the source address? This does not block the plan; the gateway rate limit covers the first release.

## Acceptance Expectations

- A user with a valid phone and code reaches their account.
- A user with a valid email and password reaches their account.
- A user who forgot the password can set a new one with a phone code.
- An expired or reused code is rejected.
