# Code Plan: <requirement title>

**Workspace:** `.sek/planning/<slug>/`
**Requirement:** REQ-001

## Goal

One paragraph: what this plan delivers.

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | <name> | <what it owns and what it does not> | <what a user can do when it works> |

## Split Rationale

- **F001**: <why it is not merged into a neighbour: the actor, outcome, or behaviour contract that differs>

## Feature Dependencies

```text
F001 ──> F003
F002 ──> F003
```

The graph must be acyclic.

## Suggested Order

1. F001
2. F002
3. F003

## Global Constraints

- <constraint> — source: <rule file, ADR, or existing module>

## Open Questions

- <question and what it blocks>
