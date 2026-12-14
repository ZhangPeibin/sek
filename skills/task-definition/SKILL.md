---
name: task-definition
description: Turn a requirement into an approved, traceable plan through four producing stages, a fresh-context verification gate after each, and a final consistency check. Use when the user invokes /sek-task-definition or asks for a feature, change, or fix that needs a plan before code.
---

# Task Definition Workflow

Runs a five-stage planning workflow inside the current coding agent. Each stage produces an artifact, passes a fresh-context verification gate, and receives its own user approval. The workflow writes Markdown under `.sek/planning/`. It never writes product code.

## When to start

- The user types `/sek-task-definition`, or
- the project's `AGENTS.md` says to start this workflow for a feature, change, or fix that needs a plan.

Do not start it for a one-line typo fix, a question, or a change the user asks you to make directly.

## Read order

1. The project's `AGENTS.md`.
2. `.sek/rules/team/ai-engineering-rules.md` and the general team rules.
3. `.sek/rules/tech/<stack>/` for the stack in use.
4. `workflow.yaml` next to this file.
5. The current stage's reference, and the current stage's section of `references/verify.md`.

Do not load later stage references or another stage's verifier questions up front.

## Workspace

Derive a kebab-case slug from the requirement name and create `.sek/planning/<requirement-slug>/`. If it exists, ask whether to resume it or pick another slug. Never overwrite a workspace. One requirement, one workspace. Feature and Ticket IDs start at `F001` and `T001`.

When the workspace is created, save the input the user supplied. For chat input, write it verbatim to `metadata/requirement-source.md`. For a file, copy it there and record the original path at the top. This file is the Requirement verifier's input. It is evidence, not an approved artifact.

Create `metadata/workflow.yaml` with `workflow: task-definition@3`, `status: in-progress`, and every stage `pending`. `references/approval-record.md` has the shape.

## Stages

Five stages, five approvals, in `workflow.yaml` order:

1. **Requirement.** `requirement-brief.md`.
2. **Code Plan.** `code-plan.md`.
3. **Specs.** One Spec per Feature.
4. **Tickets.** One or more tickets per Spec.
5. **Final Check.** `reports/consistency-report.md`.

For each producing stage:

1. Read the stage reference.
2. Check the inputs. The upstream artifacts exist, their approvals are current, and their verification records pass with matching input hashes.
3. Do the work. Write the artifacts from their templates in `assets/`.
4. Run the deterministic gate from the skill directory:
   ```sh
   python3 scripts/check_plan.py --stage <stage> <workspace>
   ```
5. Run the verification gate. Spawn a fresh-context subagent with the workspace path, the input slice in `workflow.yaml`, and the matching section of `references/verify.md`. Do not give it the stage reference, the conversation, or another verifier's findings. The verifier writes `metadata/verification/...` and returns a verdict. See `references/verify.md`.
6. Act on the verdict:
   - **L1, user decision.** Stop. Ask one question with a recommended answer. If an approved artifact must change, write a Change Proposal first. Re-verify after the answer.
   - **L2, agent fix.** Fix the artifact, rerun the script, and spawn a new fresh-context verifier. Do not ask the user.
   - **L3, record only.** Leave the artifact alone. The finding stays in the record.
   - **Upstream owner.** If the finding belongs to an upstream stage, do not fix it here. Set that stage and every downstream stage to `pending`. If the owner is approved, write a Change Proposal first. Return to the owner, fix, re-verify, and re-approve every affected stage in order.
7. Run `python3 scripts/check_verify.py --stage <stage> <workspace>`.
8. Only after the verifier passes, show the artifacts, the script output, and the verification verdict, then ask for approval. A failed verification is never approved, even if the user says yes.
9. Record the approval per `references/approval-record.md`, update `metadata/workflow.yaml`, and move to the next stage.

The stage is not complete until its approval is recorded. Do not start the next stage on a verification pass alone.

## Verification

Verification and approval are different:

- Verification is a quality gate. It is assigned by a fresh-context subagent and recorded with input hashes.
- Approval is the user's confirmation. It is recorded with artifact hashes.
- Only an L1 finding interrupts the user. L2 is fixed by the agent. L3 is recorded and shown at approval.

The verifier reads only its input slice. It never reads the conversation, the author's reasoning, another verifier's findings, or later stages. Every stage uses a fresh context. If the host has no subagent tool, open a new session that re-reads the files from disk and mark the record `subagent (fresh pass)`. If the host cannot open a new context, stop and say the independent gate cannot run. Do not fake independence.

The Spec verifier gets the Code Plan and the Spec. The Ticket verifier gets the Spec and its tickets. Upstream contradictions that need the whole chain are deferred to the Final Check.

## Approvals

Each stage has one approval entry that covers exactly that stage's artifacts:

| Stage | Approval covers |
|---|---|
| Requirement | `requirement-brief.md` |
| Code Plan | `code-plan.md` |
| Specs | every Spec |
| Tickets | every ticket |
| Final Check | `reports/consistency-report.md` |

Use this prompt shape:

```text
Approval: <Stage>
Artifacts:
- <path> (<sha256>)
Verification: <pass | fix | escalate> (<counts and L3 notes>)
<show the artifact or point to it>
Say yes to approve, or tell me what to change.
```

Never ask on a recommendation alone. Never record an approval without a passing verification.

## Final Check

Final Check verifies the whole chain, not one link:

1. **Inventory.** Every expected artifact exists and nothing is orphaned.
2. **Structure and freshness.** Run `python3 scripts/check_plan.py --stage all <workspace>` and `python3 scripts/check_verify.py <workspace>`. Every stage record passes and every input hash matches.
3. **Adversarial review.** Run the three fresh-context reviewers in `references/reviewers.md` and synthesize per `references/synthesizer.md`.
4. **Approval audit.** Every artifact is covered by exactly one active approval, every hash matches, and the report result is `PASS`.

A blocking finding here needs a Change Proposal, because every stage is already approved. Invalidate the affected approval, redo the affected stages from the owner forward, and re-run Final Check. An advisory finding is L3: record it in the report and let the report approval accept it.

When the report is approved:

1. Set `status: done` in `metadata/workflow.yaml`. The flag is a candidate until the check passes.
2. Run `python3 scripts/check_state.py <workspace>`.
3. If it fails, fix the state or the artifact and run it again, leaving `status: done` in place. If the fix changes an approved artifact, invalidate its approval and ask again before rerunning. Revert to `in-progress` only if you stop without fixing it. Do not report the workspace as done while the check fails.
4. Show the workspace path, the artifact counts, and the report path. Name implementation as the next step, then stop. Do not start it.

## Hard rules

- Classify every statement as `confirmed`, `derived`, or `unconfirmed`. Ask about unconfirmed business decisions. Never record an inference as a fact.
- Engineering rules constrain implementation. They never change a business requirement. On conflict, report it and ask.
- Specs and Tickets contain no file paths and no code. The only exception is a decision-encoding snippet from a prototype (state machine, schema, type shape), trimmed to the decision and marked `prototype-derived`.
- A blocking finding and an L1 finding stop the stage. A blocking finding in Final Check always needs a Change Proposal.
- On resume, the files are the state. Trust the artifact hashes and verification input hashes over conversation history.
- Never edit an approved artifact silently. Write a Change Proposal first (`references/change-proposal.md`).
- Never edit a verifier's verdict. If you disagree, request a second fresh-context verifier. If the two disagree, treat it as L1.
- Never repeat a sentence or a status line to fill a turn. When nothing is left to do, say so and stop.

## Publish

At workspace creation, ask once whether specs and tickets go to GitHub. Default to `local`. Record `publish: local` or `publish: github` in `metadata/workflow.yaml`.

When the report is approved and the plan says `github`, run:

```sh
sek publish github --workspace <requirement-slug>
```

Show the created, updated, and closed issues. Publishing mirrors the files; it never replaces an approval. The files under `.sek/planning/<slug>/` stay the source of truth.

## Failure

- Missing input artifact: stop at that stage. Do not improvise it.
- Invalid approval or stale verification: return that stage and every downstream stage to `pending`.
- Cycle in a Feature or Ticket graph: stop and report the cycle.
- A verifier did not finish, returned no checklist, or returned only "no problems": the verification is incomplete, never passed.
- The host cannot provide a fresh context: say so and stop. Independence is not optional.
