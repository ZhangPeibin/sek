---
name: task-definition
description: Plan a feature, change, or fix before code with staged artifacts, a fresh-context verify gate, and recorded approval. Use on /sek-task-definition or when the user asks for a plan before implementation.
---

# Task Definition Workflow

Runs the stages in `workflow.yaml` order inside the current coding agent. It writes Markdown under `.sek/planning/`. It never writes product code.

## When to start

- The user types `/sek-task-definition`, or
- the project's `AGENTS.md` says to start this workflow for a feature, change, or fix that needs a plan.

Do not start it for a one-line typo fix, a question, or a change the user asks you to make directly.

## Read order

1. The project's `AGENTS.md`.
2. `.sek/rules/team/ai-engineering-rules.md` and the general team rules.
3. `.sek/rules/tech/<stack>/` for the stack in use.
4. `workflow.yaml`.
5. The current stage's reference and its `verify.guide` files.

Load only the current stage's material.

## Workspace

Derive a kebab-case slug from the requirement name and create `.sek/planning/<requirement-slug>/`. If it exists, ask whether to resume it or pick another slug. Never overwrite a workspace. One requirement, one workspace. Feature and Ticket IDs start at `F001` and `T001`.

Save the input the user supplied as `metadata/requirement-source.md`: chat text verbatim, or a copy of a supplied file with its original path at the top. The Requirement verifier reads it. It is evidence, not an approved artifact.

Create `metadata/workflow.yaml` with `workflow: task-definition@3`, `status: in-progress`, and every stage `pending`. `references/approval-record.md` has the shape.

## Stages

Run the four producing stages in `workflow.yaml` order: Requirement (approval), Code Plan (verify), Specs (verify), Tickets (plan approval). Then run Final Check (report approval).

### Producing-stage loop

For each producing stage:

1. Read its reference and verify guide.
2. Check the inputs. Run `python3 scripts/check_verify.py --stage <upstream> <workspace>` for each upstream stage, confirm the upstream approval hash, and confirm the artifacts exist.
3. Write the artifacts from their templates in `assets/`.
4. Run the script check from the skill directory:
   ```sh
   python3 scripts/check_plan.py --stage <stage> <workspace>
   ```
5. Run the verify gate. Spawn a fresh-context verifier with the workspace path, the files in `verify.input`, the files in `verify.guide`, and the `verify.record` path. Give it nothing else. For Specs and Tickets, use one verifier per Spec as `verify.slice` says.
6. Act on the verdict:
   - L1 decision: ask one question with a recommendation. If an approved artifact must change, write a Change Proposal first.
   - L2 fix: fix the artifact, rerun the script check, and spawn a new fresh-context verifier.
   - L3 note: record it and leave the artifact alone.
   - Owner stage upstream: return to that stage. If it is approved, write a Change Proposal first. Set the owner and every downstream stage to `pending`.
7. Run `python3 scripts/check_verify.py --stage <stage> <workspace>`.
8. If this stage is an approval gate (`approval: required`), ask only after the verify gate passes, then record it with `scripts/record_approval.py` per `references/approval-record.md`. The Tickets gate records the Plan approval and covers the Code Plan, Specs, and Tickets artifacts.
9. Start the next stage after this stage's gate is complete: an approval for an approval gate, a passing verify gate for the others.

A failed verify gate is never approved, even when the user says yes.

### Final Check

Run `references/to-check.md`. It ends only when the report is approved and `scripts/check_state.py` passes. A blocking finding there needs a Change Proposal, because every producing stage is approved.

## Verification and approval

The verify gate has two parts: the script check and a fresh-context verifier. The verifier reads only its input slice, writes a verification record, and returns a verdict. The full protocol, levels, and record format are in `references/verify/protocol.md`.

Approval is the user's confirmation, recorded with artifact hashes. It is separate from verification and comes after it.

Approval is recorded at the gates marked `approval: required`: Requirement, Tickets, and Final Check. The Tickets gate records the Plan approval, which covers the Code Plan, every Spec, and every ticket. Code Plan and Specs are verify-only; their stage status is `verified`, and the Plan approval covers their artifacts. `references/approval-record.md` has the exact shape.

A finished workspace has three approval entries, not five.

Only L1 asks the user. L2 is fixed and re-verified by the agent. L3 is recorded and accepted at approval. Use a fresh context; if the host cannot provide one, stop and say so.

## Hard rules

- Classify every statement as `confirmed`, `derived`, or `unconfirmed`. Ask about unconfirmed business decisions. Never record an inference as a fact.
- Engineering rules constrain implementation. They never change a business requirement. On conflict, report it and ask.
- Specs and Tickets contain no file paths and no code. The only exception is a decision-encoding snippet from a prototype (state machine, schema, type shape), trimmed to the decision and marked `prototype-derived`.
- A blocking finding and an L1 finding stop the stage. A blocking finding in Final Check always needs a Change Proposal.
- On resume, the files are the state. Trust the artifact hashes and verification input hashes over conversation history.
- Change an approved artifact only through a Change Proposal (`references/change-proposal.md`).
- Leave a verifier's verdict as written. If you disagree, request a second fresh-context verifier. If the two disagree, treat it as L1.
- Report the workspace as done only after `scripts/check_state.py` passes.
- When nothing is left to do, say so and stop.

## Publish

At workspace creation, ask once whether specs and tickets go to GitHub. Default to `local`. Record `publish: local` or `publish: github` in `metadata/workflow.yaml`.

When the report is approved and the state says `publish: github`, run:

```sh
sek publish github --workspace <requirement-slug>
```

Show the created, updated, and closed issues. Publishing mirrors the files; it never replaces an approval. The files under `.sek/planning/<slug>/` stay the source of truth.

## Failure

- Missing input artifact: stop at that stage and name what is missing.
- Invalid approval or stale verification: return that stage and every downstream stage to `pending`.
- Cycle in a Feature or Ticket graph: stop and report the cycle.
- A verifier that does not finish, returns no checklist, or returns only "no problems": the verification is incomplete, never passed.
- The host cannot provide a fresh context: say so and stop.
