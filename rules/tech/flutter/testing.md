# Flutter Testing Rules

## Purpose

Tests let a change be made with confidence and catch a bug again after it is fixed. A widget test that pumps the real screen catches wiring bugs a unit test cannot, and a fake at the data boundary catches them without a network.

## Scope

Applies to all Flutter applications. It covers unit tests, widget tests, golden tests, and integration tests. It does not fix a coverage number.

## Principles

- Test behavior through the widget tree and public API, not private state.
- A test must be able to fail. If you cannot describe the bug it catches, delete it.
- A widget does not fetch data in `build`, so a widget test needs no server.
- Fake the repository or API client at the data boundary; do not fake a widget under test.

## Rules

### Structure and naming

1. Put tests under `test/`, mirroring `lib/`: `lib/features/orders/order_controller.dart` is tested by `test/features/orders/order_controller_test.dart`.
2. Name a test file `*_test.dart`. Name a case after the behavior: `test('rejects an amount below the minimum', ...)`.
3. Use `group` to keep the cases for one unit together.
4. Put integration tests under `integration_test/` and widget golden tests next to the widget test that owns them.

### Unit tests

5. Test models and controllers as plain Dart without a `WidgetTester` where possible.
6. Inject the repository or client into the controller so the test supplies a fake.
7. Cover normal behavior, boundary cases (empty, zero, maximum), and the error path.

### Widget tests

8. Use `testWidgets` and `tester.pumpWidget` to build the widget under test.
9. Find widgets by what the user sees or the semantics tree: `find.text`, `find.byIcon`, `find.bySemanticsLabel`, `find.byKey`. Do not reach into private `State` fields or call methods on them.
10. A presentational widget test passes in a fixed model and asserts the rendered text, icons, and disabled state. It must not need a network or a database.
11. Drive interaction with `tester.tap`, `tester.enterText`, and `tester.pump`. Assert the resulting UI, not the internal callback.
12. Test the states a controller can produce: loading, empty, error, and success. A single happy-path test does not cover a screen.

### Fakes and async

13. Prefer a hand-written fake that implements the repository interface over a mock package. The fake must return the same error types as the real implementation.
14. Do not call the network, a real database, or `DateTime.now()` in a unit or widget test. Inject the client and the clock.
15. Do not use `sleep`. Use `tester.pump(Duration)` for a known delay and `tester.pumpAndSettle()` only when the tree settles; never call `pumpAndSettle` on an infinite animation.

### Golden and integration tests

16. Use a golden test for a small, stable widget whose appearance matters. Fix the font, size, and theme so the render is deterministic.
17. Do not golden a full screen with animation, random data, or a network-driven state.
18. Use `integration_test` for a flow that needs a real device or plugin, such as file access or a platform channel. Keep these few and mark them so they can run separately.

### Regression and commands

19. When fixing a bug that could return, add a test that fails on the old code and passes on the new code.
20. Run `flutter test` before submitting. Run `flutter analyze` separately; a passing test suite does not excuse an analyzer warning.
21. Report the checks run and the ones skipped (for example a device-only integration test) instead of claiming the suite passed.

## Examples

Controller unit test with a fake repository:

```dart
test('exposes an error state when the repository fails', () async {
  final controller = OrderController(FakeOrderStore(error: StoreError.offline));

  await controller.load('1');

  expect(controller.state, isA<OrderError>());
});
```

Widget test that renders a presentational widget:

```dart
testWidgets('shows the total and disables submit when empty', (tester) async {
  await tester.pumpWidget(
    const MaterialApp(home: CartSummary(total: 0, itemCount: 0)),
  );

  expect(find.text('0.00'), findsOneWidget);
  final button = tester.widget<ElevatedButton>(find.byType(ElevatedButton));
  expect(button.onPressed, isNull);
});
```

Incorrect: asserting on private state instead of the UI.

```dart
final state = tester.state<OrderPageState>(find.byType(OrderPage));
expect(state._loading, isFalse); // reaches into implementation, not behavior
```

## Common Mistakes

- A widget test that hits the network because the widget fetches in `build`.
- Asserting on a private `State` field or a method call instead of the rendered UI.
- `pumpAndSettle` on an animation that never settles, so the test times out.
- A golden test that depends on the host font or screen size.
- A fake that returns a different error type than the real repository.
- Testing only the success state of a screen that also has loading and error states.
- A bug fix with no regression test.
