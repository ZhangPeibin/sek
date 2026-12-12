---
name: verify-retry-safety
description: Check that retries are bounded, backed off, and safe to repeat. Use when the diff adds retries, backoff, queue consumers, or a write that may run twice.
allowed-tools: Read Edit Grep
---

# Verify Retry Safety

Read each retry loop, queue consumer, and write path in the diff.

For each one, confirm:

- attempts are capped, and non-retryable errors stop the loop;
- the delay grows between attempts and includes jitter, with no tight loop;
- only idempotent operations are retried, or the call sends an idempotency key;
- a retry cannot duplicate a side effect such as a charge, email, insert, or
  publish.

Report each violation with file:line, then fix it: cap the attempts, add
backoff with jitter, and either gate a non-idempotent call behind an
idempotency key or remove the retry. Do not add a retry to hide an error that
should propagate.
