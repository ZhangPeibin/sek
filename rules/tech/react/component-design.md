# React Component Design Rules

## Purpose

Keep components small enough to read, clear in what they own, and reusable without copying. A component that fetches, transforms, and renders several kinds of data at once is hard to test and hard to change.

## Scope

Applies to React function components. Examples use TypeScript.

## Principles

- A component has one job: render a piece of the UI from its props.
- Container behavior (data, side effects) is separated from presentational rendering.
- Pass the minimum props a component needs.
- Split for a reason: reuse, a second change cause, or size. Not for symmetry.

## Rules

### Responsibilities

1. A component renders UI from its props. It does not call the network during render.
2. Put data fetching and side effects in a hook, a data layer, or a route loader, not in the render body.
3. Keep business rules out of JSX. Compute a display value in a helper or a hook, then render it.
4. A component may read context it is designed to consume. Do not read a dozen unrelated contexts in one leaf.

### Splitting

5. Split a component when it is reused, when part of it changes for a different reason, or when the function no longer fits on one screen.
6. Do not create a component for a single element that is used once. A wrapper `<div>` with no behavior is not a component.
7. When splitting, move the markup and the props it needs. Do not pass a giant props object down to reach two fields.
8. Keep a parent's state in the parent unless a child owns it. Do not lift state up "just in case".

### Props

9. Type props explicitly. Do not use `any` for props.
10. Pass primitives or focused objects. Avoid passing an entire API response and reading one field deep inside the tree.
11. Make optional props truly optional and give them a default. Do not make every prop optional.
12. Use `children` for composition instead of adding props for every slot.
13. Do not pass a setter down several levels. Pass an intent callback (`onSave`) or use the state owner closest to the consumer.
14. Spread props only when wrapping a native element or a component whose full prop type you accept. Do not spread unknown props into the DOM.

### Reuse

15. Extract a shared component only when a second place needs the same behavior. Two similar-looking blocks with different behavior stay separate.
16. A shared component's API should fit its callers. If callers keep passing flags to change behavior, the component is doing too much.
17. Prefer composition over a growing set of boolean props.

### UI and logic separation

18. Keep pure formatting and calculations in plain functions that can be tested without rendering.
19. Do not put data transformation in JSX expressions. Move it above the return or into a helper.

### Naming

20. Name a component with PascalCase and a noun that says what it renders: `OrderSummary`, not `OrderHelper`.
21. Name a boolean prop as a question: `isDisabled`, `hasError`.
22. Name an event prop `onSomething`: `onSubmit`, `onSelect`.
23. File name matches the component name: `OrderSummary.tsx`.

### Avoiding over-splitting

24. Do not create a component per JSX line.
25. Do not extract a component that is used once and takes as many props as lines it replaces.
26. Do not split a component only to make a file shorter if the parts are not independently meaningful.

## Examples

Presentational component:

```tsx
type OrderSummaryProps = {
  title: string;
  total: number;
  isPaid: boolean;
  onPay: () => void;
};

export function OrderSummary({ title, total, isPaid, onPay }: OrderSummaryProps) {
  return (
    <section>
      <h2>{title}</h2>
      <p>{formatMoney(total)}</p>
      {!isPaid && <button onClick={onPay}>Pay</button>}
    </section>
  );
}
```

Incorrect: fetch and business logic in the render body.

```tsx
function OrderSummary() {
  const [order, setOrder] = useState(null);
  fetch('/api/orders/1').then((r) => r.json()).then(setOrder); // runs every render
  const canPay = order.status !== 'paid' && order.total > 0 && !order.expired;
  return <div>...</div>;
}
```

Incorrect: boolean props that keep multiplying.

```tsx
<Button primary large rounded loading disabled outlined />
```

Prefer a variant or composition:

```tsx
<Button variant="primary" size="large" isLoading={loading} />
```

## Common Mistakes

- Fetching inside the component body so every render sends a request.
- A component that takes twelve props, most of them pass-through.
- Passing setters down several levels instead of an intent callback.
- Extracting a shared component from two screens before the behavior is actually shared.
- `any` props.
- Reading one field from a large object deep in the tree instead of passing that field.
