# Flutter State Management Rules

## Purpose

Make state predictable: one owner per piece of state, updates that are visible to the widgets that need them, and no state that outlives the screen without a reason.

## Scope

Applies to all Flutter apps. This file does not mandate a package. It states the rules that hold whichever package a project uses.

## Principles

- Each piece of state has one owner.
- Separate UI state (what is on screen) from business state (what is true in the domain).
- Model loading, success, and error as explicit states, not as a mix of booleans and nullable fields.
- Keep state as local as the screen allows.

## State categories

| State | Examples | Where it lives |
|---|---|---|
| Ephemeral UI state | Animation, tab index, text field focus | `State` in the widget that owns it, or `setState` |
| Screen state | Loading, loaded list, error, form input | A controller or notifier for that screen |
| App-wide state | Session, current user, theme, settings | An app-level provider or store |

Do not move state up a level before a second widget needs it. Do not use a global store for a tab index.

## Choosing an approach

There is no single answer. Choose by the project, and write the choice in the project README.

| Approach | Fits when | Watch out for |
|---|---|---|
| `setState` | State belongs to one widget and dies with it | Do not lift it to app scope to share it |
| Provider / `ChangeNotifier` | Small team, simple screens, state shared by a subtree | Manual `notifyListeners` is easy to forget |
| Riverpod | You want compile-safe injection, testable providers, no `BuildContext` dependency | More concepts to learn; avoid providers that wrap one field |
| Bloc / Cubit | Events are explicit, transitions must be traceable, team already uses it | Boilerplate for a simple form |

Do not run two state solutions for the same concern in one feature. Migrating is a separate change.

## Rules

### Ownership and scope

1. Give each piece of state exactly one owner. A widget must not keep a copy of state that its controller already holds.
2. Keep state at the lowest widget that needs it. Lift it only when a sibling or an ancestor needs it.
3. Put app-wide state (session, settings) in one place created above the app, not in a screen.
4. Do not store derived data. Compute it from the source state, or expose a getter.

### UI state versus business state

5. A controller holds both the screen state and the inputs it needs, but the business rules stay in the domain or service layer.
6. A widget that only renders receives its values. It does not read a global store unless the value is genuinely app-wide.
7. Do not expose a mutable list or map from a controller. Expose an unmodifiable view or a copy.

### Updates

8. Update state through a method that names the intent (`submit`, `selectTab`, `retry`), not by assigning fields from the widget.
9. Notify listeners after the state has changed, not before.
10. Do not call `setState` and then mutate a controller in the same handler; pick one owner.
11. Do not call `setState` after the widget is disposed. Check `mounted` after an `await`.

### Async state

12. Represent an async operation as an explicit state: idle, loading, success, failure. Do not infer loading from `data == null`.
13. Keep the last good data visible during a refresh, and show the loading indicator separately, when the screen allows it.
14. Handle cancellation: if the screen is disposed while a request is in flight, ignore the result instead of updating state.
15. Debounce user input that triggers a request, such as search, instead of firing one request per keystroke.

### Loading, empty, and error

16. Every screen that loads data handles four states: loading, empty, error, and data. Do not leave the empty and error states unhandled.
17. Show a retry action on error. An error with no path forward is a dead end.
18. Do not show raw exception text to the user. Show a message and log the detail.

### Widget lifecycle

19. Start a load in `initState` or when the controller is created, and cancel or ignore it in `dispose`.
20. Do not create a controller in `build`. It will be recreated on every rebuild.
21. Close listeners and streams in `dispose`.

## Examples

Explicit async state:

```dart
sealed class LoadState<T> {
  const LoadState();
}

class Loading<T> extends LoadState<T> {
  const Loading();
}

class Ready<T> extends LoadState<T> {
  const Ready(this.value);
  final T value;
}

class Failed<T> extends LoadState<T> {
  const Failed(this.message);
  final String message;
}
```

Avoiding `setState` after dispose:

```dart
Future<void> _load() async {
  final result = await widget.repo.fetch();
  if (!mounted) return;
  setState(() => _state = result);
}
```

Incorrect: multiple booleans that can disagree.

```dart
bool isLoading = false;
bool hasError = false;
Order? order;
// Nothing stops isLoading and hasError being true together.
```

## Common Mistakes

- `setState` after an `await` without a `mounted` check.
- A controller created inside `build`.
- Loading state inferred from `null`, so an empty result looks like loading.
- A global store used for a local tab index.
- Mutating a list returned by a controller, so the controller never sees the change.
- Two state packages in one feature.
- Forgetting to handle the empty list, so the screen shows a blank area.
