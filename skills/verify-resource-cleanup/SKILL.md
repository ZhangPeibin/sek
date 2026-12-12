---
name: verify-resource-cleanup
description: Check that files, connections, locks, transactions, and processes are released on every path. Use when the diff opens a resource or takes ownership of one.
allowed-tools: Read Edit Grep
---

# Verify Resource Cleanup

Read each resource the diff opens: file handles, sockets, database connections,
transactions, locks, temporary files, background tasks, and child processes.

For each one, confirm:

- release happens on success, on error, and on early return;
- release uses the language's guaranteed construct: `defer`, `with` and
  `finally`, RAII and `Drop`, `try`/`finally`, or `finally` in JavaScript;
- ownership transfer is explicit, and the original holder does not release a
  second time;
- cancellation stops background work, and temporary files are removed.

Report each violation with file:line, then move the cleanup into the
guaranteed construct so no path can skip it.

## Related project rules

The project's imported stack rules state the same requirement:
`tech/python/error-handling.md` for context managers and `finally`,
`tech/react/hooks.md` for effect cleanup, and
`tech/flutter/state-management.md` for closing listeners and streams.
