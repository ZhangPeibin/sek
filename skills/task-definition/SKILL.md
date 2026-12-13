---
name: task-definition
description: Turn a requirement into an approved, traceable plan through a plan stage and a review. Use when the user invokes /sek-task-definition or asks for a feature, change, or fix that needs a plan before code.
---

# Task Definition Workflow

Runs a two-stage planning workflow inside the current coding agent. It writes Markdown artifacts into the project. It never writes product code.

## When to start

- The user types `/sek-task-definition`, or
- the project's `AGENTS.md` says to start this workflow for a feature, change, or fix that needs a plan.

Do not start it for a one-line typo fix, a question, or a change the user asks you to make directly.

## Read order

1. The project's `AGENTS.md`.
2. `.sek/rules/team/ai-engineering-rules.md` and the general team rules.
3. `.sek/rules/tech/<stack>/` for the stack in use.
4. `workflow.yaml` next to this file.
5. The current stage's reference only: `references/to-plan.md` for Plan, `references/to-check.md` for Review.

Do not load both stage references up front.

## Workspace

Derive a kebab-case slug from the requirement name and create `.sek/planning/<requirement-slug>/`. If it exists, ask whether to resume it or pick another slug. Never overwrite a workspace. One requirement, one workspace. Feature and Ticket IDs start at `F001` and `T001`.

## Stages

Two stages, two approvals.

1. **Plan.** Produce the requirement brief, the code plan, every Spec, and every ticket in one pass. Run `scripts/check_plan.py`, fix every failure, then ask once for approval of the whole plan.
2. **Review.** Run the consistency check. Fix blocking findings through a Change Proposal. Write the report, ask for approval, run `scripts/check_state.py`, then close.

For each stage:

1. Read the stage reference.
2. Check the input artifacts. In Review, check that the plan approval is still valid.
3. Do the work. Write the artifacts from their templates in `assets/`.
4. Run the stage Gate and its scripts.
5. If the stage requires approval, show the artifacts and the gate output, then ask. Never ask on a recommendation alone. Record it per `references/approval-record.md`.
6. Update `metadata/workflow.yaml`, then move on.

When the stages are done, close the workspace per `references/to-check.md`. The workflow never starts implementation.

## Hard rules

- Classify every statement as `confirmed`, `derived`, or `unconfirmed`. Ask about unconfirmed business decisions. Never record an inference as a fact.
- Engineering rules constrain implementation. They never change a business requirement. On conflict, report it and ask.
- Specs and Tickets contain no file paths and no code. The only exception is a decision-encoding snippet from a prototype (state machine, schema, type shape), trimmed to the decision and marked `prototype-derived`.
- One plan approval covers the brief, the code plan, every Spec, and every ticket. The report has its own approval.
- A blocking consistency finding stops Development Ready.
- On resume, the files are the state. Trust them over conversation history.
- Report a workspace finished only after `scripts/check_state.py` passes on `status: done`. Write `done` first and keep it while fixing a failed check; revert to `in-progress` if you stop. Do not reopen a stage without a Change Proposal.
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
