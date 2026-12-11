Use the task-definition skill in Strict mode and plan the following change.
Work only inside this repository.

Add rate limiting to the public API. Limits are per API key. Clients should
get a clear error and headers when they are throttled. One customer wants a
global limit shared by all its keys; the platform team wants each key counted
separately.
