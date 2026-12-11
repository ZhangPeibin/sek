Use the task-definition skill in Strict mode and plan the following change.
Work only inside this repository.

Webhooks from our payment provider are delivered at least once and can
arrive out of order. Build ingestion that stores each event exactly once,
retries failed deliveries, and exposes a dead-letter queue. Retries must not
give up before the provider stops retrying.
