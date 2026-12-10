# Feature Spec F004: Verification code

**Feature:** F004
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

Phone login and password reset both need a short-lived code that proves the user holds the phone.

## Goal

Issue, deliver, and verify six-digit codes with a fixed lifetime and resend cooldown.

## Scope

- Generate a code for a phone number.
- Deliver it through the SMS provider.
- Verify a code once.
- Enforce expiry, resend cooldown, and attempt limit.

## Out of Scope

- Session creation. That belongs to F001 and F003.
- Choosing or configuring the SMS provider.

## User Stories

1. As an end user, I want a code sent to my phone, so that I can prove I hold it.

## Functional Requirements

- A code is six digits and is valid for five minutes from issue.
- Only one code is active per phone number; issuing a new one invalidates the previous.
- A new code can be requested sixty seconds after the last issue.
- A correct code can be verified once. A second verification of the same code fails.
- Five wrong attempts invalidate the code.

## Business Rules

- Codes are stored hashed, never in plaintext.
- The response never reveals whether the phone number belongs to an account.

## State Transitions

- `none` --issue--> `active`
- `active` --verify ok--> `used`
- `active` --five minutes--> `expired`
- `active` --five wrong attempts--> `invalidated`
- `active` --issue new--> `invalidated`

## Error Handling

- Expired code: reject with "code expired", and allow a new request if the cooldown passed.
- Wrong code: reject with "code is not valid"; increment attempts.
- Resend too soon: reject and state the remaining seconds.
- SMS provider failure: return a retryable error; do not mark the code as delivered.

## Edge Cases

- A second request during the cooldown does not issue a new code.
- Verifying after the code is used fails, even with the right digits.
- A phone number with no account gets the same response as one with an account.

## Acceptance Criteria

- **AC-01**: A requested code is six digits and expires five minutes after issue.
- **AC-02**: A second request within sixty seconds is rejected and reports the remaining wait.
- **AC-03**: A correct, unexpired code verifies once; a second attempt with the same code fails.
- **AC-04**: A fifth wrong attempt invalidates the code, and the next correct attempt fails.

## Testing Decisions

- Seam: the code service's public functions (`issue`, `verify`).
- Why: both F001 and F003 call the same seam, so its tests cover both consumers' contract.
- Prior art: the existing session service tests.

## Dependencies

- None.

## Open Questions

- Which SMS provider is used in each environment? Does not change behaviour.
