# React Rules

Rules for React applications. They assume the [team rules](../team/README.md) already apply and use TypeScript in examples.

## Files

| File | Covers |
|---|---|
| [component-design.md](component-design.md) | Component roles, splitting, props, reuse, UI and logic separation, naming |
| [hooks.md](hooks.md) | Hook rules, `useEffect`, `useMemo`, `useCallback`, custom hooks, dependencies |

## Minimum expectations

- The project type-checks and lints with the configured commands.
- Components render what they are given and do not fetch data inline in the render path.
- A `useEffect` has a correct dependency list and a cleanup where needed.
- `useMemo` and `useCallback` are used for a measured reason, not by default.

Framework choices (Next.js, Vite, Remix) follow the project. These rules apply to all of them.
