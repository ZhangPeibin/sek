# React Testing Rules

## Purpose

Tests let a change be made with confidence and catch a bug again after it is fixed. A test that passes while the component is broken, because it asserts on a mock instead of the rendered output, does neither.

## Scope

Applies to React applications and libraries. Examples use TypeScript with React Testing Library. It does not fix a coverage number.

## Principles

- Test behavior the way a user experiences it: render, interact, and assert on what is on screen.
- A test must be able to fail. If you cannot describe the bug it catches, delete it.
- Query by role, label, or text, the same way a user or assistive tool finds the element.
- Fake the network at the boundary; do not mock React itself.

## Rules

### Setup and naming

1. Use the test runner the project already has (Vitest or Jest). Add one only when the project has none and the change needs a test.
2. Put a test next to the component or hook it covers: `useHealthPolling.test.ts`, `StatusBadge.test.tsx`.
3. Name a test after the behavior and the expected result: `test('disables submit while the request is pending', ...)`.

### Queries and interaction

4. Render the real component with React Testing Library and assert on the DOM.
5. Query by role, accessible name, label, or visible text (`getByRole`, `getByLabelText`, `getByText`). Use `data-testid` only when no role or text identifies the element.
6. Do not query by CSS class, tag chains, or component internals; those break on a rename that no user sees.
7. Use `@testing-library/user-event` for clicks and typing so the interactions match a real user. Prefer it over `fireEvent`.
8. Assert what the user sees after an action, not that a callback prop was called.

### Async and effects

9. Use `findBy*` queries or `waitFor` for async results. Do not use a fixed `setTimeout` or `sleep`.
10. Wrap state updates that happen outside an event handler in `act` when the library requires it; prefer the async helpers that do it for you.
11. When a component uses a timer, use the runner's fake timers (`vi.useFakeTimers()` or `jest.useFakeTimers()`), advance them in the test, and restore real timers afterward.
12. Test that an effect cleans up: unmount, or let the request resolve after unmount, and assert that no state update or warning fired.

### Network and hooks

13. Fake the network with MSW or a fake client passed through props or context. Do not hit the real API in a unit test.
14. Test a custom hook through a small host component or `renderHook`, and assert the value it returns and the state changes a user would see.
15. Do not mock a hook module wholesale to avoid rendering the component; that tests the mock, not the component.

### States and regression

16. Cover the states a component can produce: loading, empty, error, and success. A single happy-path test does not cover a data-driven screen.
17. Use a snapshot only for small, stable output. Do not snapshot a whole page, and read the snapshot diff before committing it.
18. When fixing a bug that could return, add a test that fails on the old code and passes on the new code.
19. Run the project's test command, plus the typecheck and lint the repository requires, before submitting. Report the checks run and any skipped.

## Examples

Behavior test with role query and user interaction:

```tsx
test('disables submit while the request is pending', async () => {
  const user = userEvent.setup();
  render(<TransferForm onSubmit={() => new Promise(() => {})} />);

  await user.type(screen.getByLabelText('Amount'), '10');
  await user.click(screen.getByRole('button', { name: 'Send' }));

  expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
});
```

Async result with a boundary fake:

```tsx
test('shows an error when the request fails', async () => {
  server.use(http.get('/api/health', () => HttpResponse.error()));
  render(<HealthPanel />);

  expect(await screen.findByRole('alert')).toHaveTextContent('unavailable');
});
```

Incorrect: asserting on a mock call instead of the rendered result.

```tsx
render(<TransferForm onSubmit={onSubmit} />);
await userEvent.click(screen.getByText('Send'));
expect(onSubmit).toHaveBeenCalled(); // proves the handler fired, not that the UI is correct
```

## Common Mistakes

- Querying by class name or `container.querySelector`, so the test breaks on a style change.
- `sleep` or a fixed `setTimeout` instead of `findBy*` and `waitFor`.
- Mocking the hook or the child component under test, so the test passes with the real code broken.
- Asserting only that a callback was called, not what the user sees.
- A wide snapshot that fails on any unrelated change and gets blindly updated.
- Forgetting to restore fake timers, so later tests hang.
- A bug fix with no regression test.
