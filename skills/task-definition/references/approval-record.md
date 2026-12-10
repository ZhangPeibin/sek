# Approval Record

Approval happens in the conversation. The user does not run a command.

## Recording

When the user approves an artifact:

1. Compute its digest:

```sh
shasum -a 256 <artifact>
```

Use `sha256sum` on Linux.

2. Append to `.sek/planning/<slug>/metadata/workflow.yaml`:

```yaml
mode: strict
stage: requirement
approvals:
  - stage: requirement
    artifact: requirement-brief.md
    sha256: 9f2c41...
    approved_at: 2026-12-10T14:32:00+08:00
    said: "需求没问题，可以继续。"
```

3. Quote the user's words exactly. Do not paraphrase them into a stronger statement.

## Checking

Before a later stage uses an approved artifact:

1. Recompute the digest.
2. Compare it with the record.
3. If they differ, the approval is invalid. Tell the user which artifact changed, send that stage back to pending, and do not proceed on the old approval.

## Limit

This proves which version was approved and that it has not changed since. It does not prove the user rather than the agent wrote the confirmation, because the agent records both.

Say this plainly if asked. A team that needs the stronger guarantee can approve with a commit authored by the user instead.

## Multiple artifacts

A per-Spec approval records one row per `specs/FNNN-*.md`. Approving one Spec never approves another.
