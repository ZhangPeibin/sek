---
name: verify-timeouts
description: Check that every outbound call in the diff has a finite deadline. Use when the diff adds or changes HTTP, database, queue, RPC, or subprocess calls.
allowed-tools: Read Edit Grep
---

# Verify Timeouts

Read each outbound call the diff adds or changes: HTTP requests, database
queries, cache and queue operations, RPCs, and subprocesses.

For each call, confirm:

- the call or its client sets a timeout, deadline, or context deadline;
- the value is finite and not a placeholder such as `0` or "no timeout";
- the deadline is no longer than the caller's own deadline, so a slow
  dependency cannot outlive the request.

Report each violation with file:line, then add a deadline. Use the language's
mechanism: `context.WithTimeout` or `http.Client.Timeout` in Go, `timeout=` or
`asyncio.timeout` in Python, `.timeout(...)` in Rust, `AbortSignal.timeout` in
JavaScript, and `.timeout(...)` in Dart. Take the value from the project's
configuration. If no value exists, report the call and skip the edit instead
of inventing one.

## Related project rules

The project's imported stack rules state the same requirement:
`tech/flutter/architecture.md` handles transport failures in the data layer,
and `tech/go/error-handling.md` keeps `context.DeadlineExceeded` visible to
callers.
