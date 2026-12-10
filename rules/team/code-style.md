# Code Style Rules

## Purpose

Keep code consistent, readable, and maintainable. A style that changes per author or per file slows review and hides the real defects. Technology-specific conventions live under `rules/tech/`.

## Scope

Applies to all code in every repository the team owns. Stack rules in `rules/tech/` add language-specific conventions; this file states the shared baseline.

## Principles

- Consistency with the existing code beats a personal preference.
- A formatter decides formatting; review decides behavior.
- A comment explains why; the code explains what.
- Keep each change focused, so a style diff does not hide a logic change.

## Rules

### Consistency

1. Follow the project's existing conventions and formatting configuration.
2. Do not introduce a new style when the project already has one.
3. Do not reformat or restyle unrelated code.

### Naming

4. Use clear, meaningful, and consistent names.
5. Avoid ambiguous abbreviations and misleading names.
6. Prefer full words over clever short forms when clarity suffers.

### Functions and structure

7. Keep a function focused on a single responsibility.
8. Avoid unnecessary nesting and complexity.
9. Prefer early returns when they improve readability.
10. Do not build deep nested conditionals when flatter control flow is clearer.

### Comments

11. Write comments to explain why, not to repeat what the code does.
12. Remove outdated or misleading comments.
13. Do not leave commented-out code.

### Formatting

14. Use the project's configured formatter and linter.
15. If no configuration exists, follow the language's standard conventions.
16. Do not mix formatting-only changes with logic changes.

## Examples

Early return, correct:

```go
func (s *Service) Get(ctx context.Context, id string) (*Order, error) {
    o, err := s.store.Find(ctx, id)
    if err != nil {
        return nil, err
    }
    return o, nil
}
```

Deep nesting that the early return removes, incorrect:

```go
func (s *Service) Get(ctx context.Context, id string) (*Order, error) {
    o, err := s.store.Find(ctx, id)
    if err == nil {
        if o != nil {
            return o, nil
        }
        return nil, ErrNotFound
    }
    return nil, err
}
```

## Common Mistakes

- Reformatting an entire file while fixing one line.
- Introducing a personal naming or style preference into a codebase that already has conventions.
- Leaving large blocks of commented-out code.
- Writing comments that only restate the obvious.
- Using vague names such as `data`, `temp`, `info`, or `handle2`.
