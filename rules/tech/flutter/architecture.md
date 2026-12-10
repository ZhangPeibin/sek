# Flutter Architecture Rules

## Purpose

Keep a widget tree that can be tested and changed. When widgets fetch data, hold business rules, and render at the same time, a change to one breaks the others and no widget can be tested without a network.

## Scope

Applies to Flutter applications. Small one-screen tools may keep a flatter structure, but the separation of data from UI still applies.

## Principles

- A page composes. A widget renders what it is given.
- Business logic and data access live outside the widget tree.
- Depend on an abstraction at the data boundary so tests and previews can run without a server.
- Add structure when the screen demands it, not before.

## Layers

| Layer | Responsibility | Must not |
|---|---|---|
| UI (pages, widgets) | Render state, capture input, call a controller or notifier | Call the network or database directly |
| State / controller | Hold UI state, run use cases, expose loading and error | Build widgets |
| Data (repository) | Fetch, cache, map remote and local data | Hold widget state |
| Model | Plain data types and their rules | Import Flutter UI code |

## Rules

### Widgets and pages

1. A page is responsible for layout and for connecting a screen to its state. It does not contain business rules.
2. A reusable widget receives what it needs through its constructor. It does not fetch its own data.
3. Split a widget when it has a second reason to rebuild, when it is reused, or when `build` no longer fits on one screen. Do not split every `Row` into a widget.
4. Keep `build` free of network calls, file access, and state mutation. Compute display values; do not start them.
5. Put side effects in lifecycle callbacks or in the state layer, not in `build`.

### Pages and business logic

6. Business rules live in a controller, notifier, or service, never in a `State` class or a widget callback.
7. A widget calls an intent ("submit order") on its controller. The controller decides what that means.
8. Keep a widget's constructor small. Pass a model or the few fields it uses, not the whole app state.

### Data layer and networking

9. Wrap network access in a repository or API client. Do not call an HTTP library from a widget or a controller.
10. Map transport models (JSON) to app models at the data layer. Do not pass raw maps or JSON into widgets.
11. Handle HTTP errors, timeouts, and malformed responses in the data layer and return a typed result. Do not let a transport exception reach a widget.
12. Read base URLs, keys, and environment values from configuration, not hard-coded strings scattered across files.

### Module organization

13. Organize by feature for a multi-screen app: `features/orders/` with its pages, widgets, state, and data inside. Do not spread one feature across `screens/`, `models/`, and `services/` when the app has several features.
14. A feature may depend on shared code. Shared code must not depend on a feature.
15. Keep shared widgets in one place with a clear name (`shared/widgets`), and only move a widget there when a second feature uses it.

### Dependencies

16. Add a package only when it replaces code you would otherwise maintain, and check that it is maintained.
17. Commit `pubspec.lock` for an application.
18. Hide a third-party package behind a small wrapper where it is used in many places, so it can be replaced. Do not wrap a package used in one file.

### Avoid over-abstraction

19. Do not create a repository, a use-case class, and an interface for a screen that reads one field.
20. Do not add dependency injection framework, code generation, or a full clean-architecture tree for a small app. Introduce them when the test or feature pressure exists.

## Examples

Correct: widget renders what it is given.

```dart
class OrderTile extends StatelessWidget {
  const OrderTile({super.key, required this.order});

  final Order order;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      title: Text(order.title),
      subtitle: Text(order.statusLabel),
    );
  }
}
```

Incorrect: widget fetches its own data and holds a business rule.

```dart
class OrderTile extends StatefulWidget {
  @override
  State<OrderTile> createState() => _OrderTileState();
}

class _OrderTileState extends State<OrderTile> {
  Order? _order;

  @override
  void initState() {
    super.initState();
    http.get(Uri.parse('https://api.example.com/orders/1')).then((r) { ... });
  }
  // build also decides whether the order is refundable
}
```

Correct: controller runs the use case; page renders the state.

```dart
class OrderController extends ChangeNotifier {
  OrderController(this._repo);

  final OrderRepository _repo;
  LoadState state = LoadState.idle;
  Order? order;

  Future<void> load(String id) async {
    state = LoadState.loading;
    notifyListeners();
    final result = await _repo.fetch(id);
    switch (result) {
      case Ok(:final value):
        order = value;
        state = LoadState.ready;
      case Err(:final error):
        state = LoadState.failed;
    }
    notifyListeners();
  }
}
```

## Common Mistakes

- A `StatefulWidget` that calls the API in `initState` and also renders the result.
- Passing `BuildContext` into a repository or controller.
- Raw `Map<String, dynamic>` reaching a widget.
- A `services/` folder that becomes a set of global objects.
- Creating an interface and a use case for every one-line method.
- Rebuilding the whole page when a single row changes, because state sits at the top.
