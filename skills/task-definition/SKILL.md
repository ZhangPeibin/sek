---
name: task-definition
description: Turn a requirement into an approved, traceable development plan through five stages. Use when the user invokes /sek-task-definition or asks for a feature, change, or fix that needs a plan before code.
---

# Task Definition Workflow
This skill runs a five-stage planning workflow inside the current coding agent. It produces Markdown artifacts in the project; it does not write product code.

## When to start

Start when either is true:

- The user types `/sek-task-definition`.
- The project's `AGENTS.md` says to start this workflow when a user asks for a feature, change, or fix that needs a plan.

Do not start it for a one-line typo fix, a question, or a change the user explicitly asks you to do directly.

## Read order

Read only what the current stage needs:

1. The project's `AGENTS.md`.
2. `.sek/rules/team/ai-engineering-rules.md` and the general team rules.
3. The rules under `.sek/rules/tech/<stack>/` for the stack in use.
4. `workflow.yaml` next to this `SKILL.md`.
5. The current stage's reference file, relative to this `SKILL.md`.

Do not read every stage reference up front. Loading all of them lowers output quality and wastes context.

## Mode

Both modes are available.

If the user names a mode, use it. Otherwise ask once:

```text
Strict: approve every stage.
Adaptive: merge small work into one stage; same artifacts and checks.
```

When the user picks Adaptive, read `references/adaptive-mode.md` before starting. Record the mode in `metadata/workflow.yaml`.

## Workspace

Derive a kebab-case slug from the requirement name, state the path, and create it:

```text
.sek/planning/<requirement-slug>/
```

If the directory already exists, ask whether to resume it or choose another slug. Never overwrite an existing workspace.

One requirement gets one workspace. Feature and Ticket IDs start at `F001` and `T001` inside it.

## Running a stage

For each stage in mode order:

1. Confirm the stage is implemented. If not, stop and say which stage is pending.
2. Read the stage reference.
3. Confirm the input artifact exists and its approval is still valid.
4. Do the work and write the artifact from its template.
5. Run the stage's quality check and handoff check.
6. When the mode requires approval, show the artifact and ask. Record the approval per `references/approval-record.md`.
7. Update the stage in `metadata/workflow.yaml`.
8. Move to the next stage.

Stage 3 repeats for every Feature, and Stage 4 for every Spec. In those stages approval is per artifact: approving F001 never approves F002, and approving one ticket set does not approve another Spec's tickets.

## Hard rules

- Classify every statement as a confirmed fact, derived information, or an unconfirmed decision. Ask about unconfirmed business decisions. Never record an inference as a fact.
- Engineering rules constrain implementation. They never change a business requirement. If they conflict, report the conflict and ask.
- Specs and Tickets contain no file paths or code snippets, because they go stale. The exception is a decision-encoding snippet from a prototype.
- A blocking consistency finding stops Development Ready.
- On resume, the artifacts are the state. Do not trust conversation history over a file.

## Approvals

An approval is an entry with an id, the stage, the artifacts and their sha256, the time, and the user's quoted words. The stage summary points at the entries that currently authorize it. Editing an artifact invalidates its entry. See `references/approval-record.md`.

## Changes after approval

An approved artifact is never edited silently. Follow `references/change-proposal.md`: write the proposal, get an explicit decision, invalidate only the affected approvals, and rerun only the affected stages plus the Consistency Check.

## Publish

At plan creation, ask once whether specs and tickets should also be published to GitHub. Default to local. Record `publish: local` or `publish: github` in `metadata/workflow.yaml`.

After the consistency report is approved, when the plan says `github`, run:

```sh
sek publish github --workspace <requirement-slug>
```

Show the created, updated, and closed issues. Publishing mirrors the files; it never replaces an approval. The files under `.sek/planning/<slug>/` stay the source of truth.

## Failure

- Missing input artifact: stop at the stage, do not improvise it.
- Invalid approval: send that stage back to pending.
- Cycle in a Feature or Ticket graph: stop and report the cycle.
- Blocking finding: stop before Development Ready.
- A reviewer that did not finish: the review is incomplete, never passed.
- An approved artifact must change: write a Change Proposal before editing it.
