# Adaptive Mode

Adaptive keeps every artifact and every quality check of Strict mode. It only merges stages for small work.

## When it applies

A requirement that is a single Feature:

- one user-visible capability,
- one Spec,
- no meaningful cross-Feature ordering.

If you cannot state the whole work as one Feature with a one-line boundary, it is not Adaptive work.

## What merges

Code Planning merges into Requirement. The stage produces both:

- `requirement-brief.md`
- `code-plan.md` with exactly one Feature row and no dependency edges

One approval covers both artifacts. Record a hash for each.

## What never merges or skips

- The Requirement approval. It cannot be skipped, only merged with Code Planning.
- Each Spec approval.
- The Consistency Check.
- The final report approval.
- At least one Ticket per Spec.

A merged stage still has to pass both stages' quality and handoff checks.

## Escalation

Stop and ask when any of these appears:

- a second Feature,
- work that spans several existing Features,
- an unconfirmed business decision that changes scope,
- a cross-cutting refactor.

Ask one question:

```text
This is more than one Feature. Continue in Strict mode and confirm the split,
or stay Adaptive and confirm the Feature list explicitly?
```

### Upgrading to Strict

1. Keep every approved artifact and its record.
2. Run Code Planning to formalize the Feature list and DAG.
3. Ask for approval of the split.
4. Keep Specs that are unaffected and already approved. Invalidate only the ones whose Feature boundary moved.
5. Record the mode change and the reason in `metadata/workflow.yaml`.

Do not redo approved work just because the mode changed.

## Record

`metadata/workflow.yaml` holds:

```yaml
mode: adaptive
merged: [code-planning]
mode_changes:
  - at: 2026-12-10T15:10:00+08:00
    from: adaptive
    to: strict
    reason: "a second Feature appeared"
```

## Example

Requirement: "Add an image captcha to the login page."

- Requirement: one brief, one open question if the failure limit is unclear.
- Code Plan: one line, `F001 image captcha`, no edges.
- Spec: one Spec with numbered acceptance criteria.
- Tickets: one or more vertical slices.
- Consistency Check: normal.

A requirement like "add login with phone, email, and password reset" is three Features. Run Strict.
