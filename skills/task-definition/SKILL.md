---
name: task-definition
description: Turn a requirement into an approved, traceable development plan through five stages. Use when the user invokes /sek-task-definition or asks for a feature, change, or fix that needs a plan before code.
---

# Task Definition Workflow

Runs a five-stage planning workflow inside the current coding agent. It writes Markdown artifacts into the project. It never writes product code.

## When to start

- The user types `/sek-task-definition`, or
- the project's `AGENTS.md` says to start this workflow for a feature, change, or fix that needs a plan.

Do not start it for a one-line typo fix, a question, or a change the user asks you to make directly.

## Read order

1. The project's `AGENTS.md`.
2. `.sek/rules/team/ai-engineering-rules.md` and the general team rules.
3. `.sek/rules/tech/<stack>/` for the stack in use.
4. `workflow.yaml` next to this file.
5. The current stage's reference only.

Do not load every stage reference up front.

## Mode

If the user names a mode, use it. Otherwise ask once:

```text
Strict: approve every stage.
Adaptive: merge small work into one stage; same artifacts and checks.
```

For Adaptive, read `references/adaptive-mode.md` first. Record the mode in `metadata/workflow.yaml`.

## Workspace

Derive a kebab-case slug from the requirement name and create `.sek/planning/<requirement-slug>/`. If it exists, ask whether to resume it or pick another slug. Never overwrite a workspace. One requirement, one workspace. Feature and Ticket IDs start at `F001` and `T001`.

## Stage loop

For each stage in the mode's order:

1. Read the stage reference.
2. Check that the input artifact exists and its approval is still valid (`references/approval-record.md`).
3. Do the work. Write the artifact from its template in `assets/`.
4. Run the stage's Gate checklist.
5. If the mode requires approval, show the artifact and the gate result, then ask. Never ask on a recommendation alone. Record it per `references/approval-record.md`.
6. Update `metadata/workflow.yaml`, then move to the next stage.

Spec Definition runs once per Feature and Ticket Breakdown once per Spec. Approval is per artifact.

When the mode's order is exhausted, close the workspace: set `status: done` in `metadata/workflow.yaml`, show the workspace path, the artifact counts, and the next step, then stop. The workflow never starts implementation.

## Hard rules

- Classify every statement as `confirmed`, `derived`, or `unconfirmed`. Ask about unconfirmed business decisions. Never record an inference as a fact.
- Engineering rules constrain implementation. They never change a business requirement. On conflict, report it and ask.
- Specs and Tickets contain no file paths and no code. The only exception is a decision-encoding snippet from a prototype (state machine, schema, type shape), trimmed to the decision and marked `prototype-derived`.
- Approving F001 never approves F002. Approving one Spec's tickets never approves another Spec's tickets.
- In Strict mode every stage has its own approval entry. One entry covers several stages only when Adaptive merged them.
- A blocking consistency finding stops Development Ready.
- On resume, the files are the state. Trust them over conversation history.
- A finished workspace carries `status: done`, and only after `scripts/check_state.py` passes. Do not reopen a stage without a Change Proposal.
- Never repeat a sentence or a status line to fill a turn. When nothing is left to do, say so and stop.
- Never edit an approved artifact silently. Write a Change Proposal first (`references/change-proposal.md`).

## Publish

At plan creation, ask once whether specs and tickets go to GitHub. Default to `local`. Record `publish: local` or `publish: github` in `metadata/workflow.yaml`.

When the report is approved and the plan says `github`, run:

```sh
sek publish github --workspace <requirement-slug>
```

Show the created, updated, and closed issues. Publishing mirrors the files; it never replaces an approval. The files under `.sek/planning/<slug>/` stay the source of truth.

## Failure

- Missing input artifact: stop at that stage. Do not improvise it.
- Invalid approval: return that stage to pending.
- Cycle in a Feature or Ticket graph: stop and report the cycle.
- A reviewer did not finish: the review is incomplete, never passed.
