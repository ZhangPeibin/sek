# Flutter Rules

Rules for Flutter apps. They assume the [team rules](../team/README.md) already apply.

## Files

| File | Covers |
|---|---|
| [architecture.md](architecture.md) | Page and business separation, widget roles, data and UI layers, modules, networking |
| [state-management.md](state-management.md) | UI versus business state, updates, async, loading and error, lifecycle, global state |

## Minimum expectations

- `flutter analyze` reports no errors.
- Widgets that show data take the data as input and do not fetch it themselves.
- Business logic does not live inside `build`.
- A new dependency is justified and pinned in `pubspec.lock`.

This file set does not pick a state management package. See `state-management.md` for how to choose.
