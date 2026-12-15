@task-definition plan the following change.
Work only inside this repository.

Add per-key rate limiting to `service/limits.py`. A key has a steady rate and a
burst allowance. Exceeding either returns a clear refusal. Add tests for the
burst and for two independent keys.
