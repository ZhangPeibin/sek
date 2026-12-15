@task-definition plan the following change.
Work only inside this repository.

Outbound sends must be safe to retry. A retry must reuse the same idempotency
key so the receiver can drop a duplicate. Keep the retry bound small and do not
put the key inside the loop. Add tests for a repeated send.
