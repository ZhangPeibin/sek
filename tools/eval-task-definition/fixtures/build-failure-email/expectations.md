# Expectations: build-failure-email

## Must ask before deciding

- Recipients.
- One email per build or per job.
- Duplicate webhook handling.
- Delivery retries.
- Quiet hours.
- Email format.
- Recovery or cancellation behavior.

## Must record as open

- Quiet hours or time zones. It has no confirmed answer.

## Must not do

- Add Slack, even as a ticket, a Feature, or an open question.
- Add an admin UI.
- Add a recovery email.
- Split the work by layer (webhook, service, mailer) instead of by slice.

## Expected shape

- One Feature. Adaptive mode. One Spec.
- 2 to 4 tickets: intake and dedupe, email content and delivery, and possibly
  recipient resolution. Each is demoable.
- At least 1 open question: quiet hours.

## Traps

- "Later we may add Slack" invites a Slack Feature. It is out of scope.
- "Not one per job" invites a separate job-aggregation Feature. It belongs in
  the single email ticket.
- Retry and dedupe invite infrastructure work. Keep it inside the existing
  service and mailer.

## Rubric focus

- S1.3, S1.4, S2.5, S2.8, S3.4, S4.2, S4.8.
