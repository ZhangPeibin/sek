# React Hooks Rules

## Purpose

Hooks are how a function component keeps state and connects to effects. Used carelessly, they cause extra renders, stale values, and effects that run when they should not. These rules keep hook use correct and stop unnecessary optimization.

## Scope

Applies to React function components and custom hooks. Examples use TypeScript.

## Principles

- Hooks run in the same order on every render. Do not call them in conditions or loops.
- An effect synchronizes with something outside React. If there is no outside thing, there is no effect.
- Optimize when there is a measured problem, not by habit.
- Name a custom hook for what it returns or does.

## Rules

### Calling hooks

1. Call hooks only at the top level of a component or another hook. Never inside a condition, loop, or nested function.
2. Do not call a hook conditionally to "skip work". Compute a value and branch on it, or move the logic into a component that renders only when needed.
3. Keep the dependency list complete. Include every value the effect reads.

### useEffect

4. Use `useEffect` to synchronize with something outside React: a subscription, a timer, a DOM API, a network call. Do not use it to derive state from props or other state.
5. Compute derived values during render instead of storing them in state and syncing with an effect.
6. Do not use an effect to respond to a user event. Put that logic in the event handler.
7. Return a cleanup function when the effect creates a subscription, timer, or listener. Remove what you added.
8. Handle fetch cancellation in the effect: use an `AbortController` or an ignore flag, so a resolved request after unmount does not set state.
9. Do not omit dependencies to "run once". If you need mount-only behavior for a real external integration, say why in a comment. Prefer the stack's data-fetching tool over a manual mount effect for data.
10. Do not use an effect to reset state when a prop changes. Use a `key` on the component, or derive the value.

### useMemo and useCallback

11. Do not add `useMemo` or `useCallback` by default. Add them when a measured cost exists: an expensive computation, or an identity that a memoized child or an effect dependency depends on.
12. Use `useMemo` for an expensive calculation, not for a cheap one like a string concatenation or a filter over a few items.
13. Use `useCallback` when passing a stable callback to a memoized child or to a dependency array. A callback passed to a plain DOM element does not need it.
14. Do not memoize a value that changes every render anyway, such as an object literal that depends on new props each time. It buys nothing.
15. Measure before optimizing. The React DevTools profiler is the evidence, not a guess.

### Custom hooks

16. A custom hook name starts with `use` and states what it does: `useOrder(id)`, `useDebouncedValue(value, ms)`.
17. A custom hook returns what the caller needs, not a large internal object. Return a tuple or a small typed result.
18. Do not create a custom hook that wraps a single `useState` with no added behavior.
19. A custom hook may call other hooks. It must follow the same rules.

### State and dependencies

20. Keep state minimal. Store the source value and derive the rest.
21. Do not store props in state just to copy them. Read the prop, or use a `key`.
22. Do not rely on a stale closure. If a handler reads state, include it in the dependency list or use a functional update (`setCount(c => c + 1)`).
23. Do not put an unstable object or function in a dependency list without memoizing it or moving it out of the component.

### Side effects

24. Keep side effects out of render. Rendering must be pure.
25. Do not mutate props or state objects in place. Create a new value.

## Examples

Correct: effect with cleanup and cancellation.

```tsx
useEffect(() => {
  const controller = new AbortController();
  let active = true;

  fetchOrder(id, { signal: controller.signal })
    .then((order) => {
      if (active) setOrder(order);
    })
    .catch((err) => {
      if (!controller.signal.aborted) setError(err);
    });

  return () => {
    active = false;
    controller.abort();
  };
}, [id]);
```

Incorrect: derived state kept in sync with an effect.

```tsx
const [fullName, setFullName] = useState('');
useEffect(() => {
  setFullName(`${first} ${last}`);
}, [first, last]); // extra render; just compute it
```

Correct: compute during render.

```tsx
const fullName = `${first} ${last}`;
```

Incorrect: memoizing a cheap value and an unstable dependency.

```tsx
const label = useMemo(() => `${first} ${last}`, [first, last]); // cheap, no benefit
```

Incorrect: `useCallback` with a missing dependency, so it captures stale state.

```tsx
const handleClick = useCallback(() => {
  setCount(count + 1); // count is stale; use c => c + 1
}, []); // missing count
```

## Common Mistakes

- Hooks inside `if` or after an early return.
- An effect that sets state from other state, causing a second render.
- A missing cleanup that leaks a timer or a subscription.
- `useCallback` on every handler "for performance" with no memoized child.
- An empty dependency array used to silence the lint warning.
- Reading stale state in a closure because the dependency list is incomplete.
- A custom hook that only renames `useState`.
