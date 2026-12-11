# Adaptive Mode

Adaptive keeps every artifact and every quality check of Strict mode. It only merges stages for small work.

## When it applies

The requirement is one Feature: one user-visible capability, one Spec, and no meaningful cross-Feature ordering. If you cannot state the whole work as one Feature with a one-line boundary, it is not Adaptive work.

## What merges

Code Planning merges into Requirement. The stage produces both:

- `requirement-brief.md`
- `code-plan.md` with exactly one Feature row and no dependency edges

One approval covers both artifacts. Record a hash for each.

## What never merges or skips

- The Requirement approval (it can only merge with Code Planning).
- Each Spec approval.
- The Consistency Check and its report approval.
- At least one Ticket per Spec.

A merged stage still passes both stages' Gates.

## Escalation

Stop and ask when any of these appears: a second Feature, work spanning several existing Features, an unconfirmed business decision that changes scope, or a cross-cutting refactor. Ask:

```text
This is more than one Feature. Continue in Strict mode and confirm the split,
or stay Adaptive and confirm the Feature list explicitly?
```

### Upgrading to Strict

1. Keep every approved artifact and its record.
2. Run Code Planning to formalize the Feature list and graph, then ask for approval of the split.
3. Keep unaffected, approved Specs. Invalidate only the Specs whose Feature boundary moved.
4. Record the mode change and its reason in `metadata/workflow.yaml`.

Do not redo approved work just because the mode changed.

## Record

`metadata/workflow.yaml`:

```yaml
mode: adaptive
merged: [code-planning]
mode_changes:
  - at: 2026-12-10T15:10:00+08:00
    from: adaptive
    to: strict
    reason: "a second Feature appeared"
```
