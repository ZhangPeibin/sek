---
name: plan-it
description: Turn a requirement into an approved, traceable plan under .sek/planning/ before any code is written, with a fresh-context verify gate at every stage.
disable-model-invocation: true
---

# Plan It Workflow

Turn a requirement into an approved, traceable plan under `.sek/planning/`.
It writes Markdown only and never writes product code.

## Read order

1. `workflow.yaml`.
2. The current stage's reference and its `verify.guide` files. Read no other stage's material.

## Workspace

Create `.sek/planning/<requirement-slug>/` once per requirement. Derive a kebab-case slug from the requirement name; if the workspace exists, ask whether to resume it or pick another slug. Never overwrite a workspace.

Create `metadata/workflow.yaml` with the initial state in `references/approval-record.md`. Ask once whether specs and tickets go to GitHub, and record `publish: local` or `publish: github`.

## Process

Run the stages in `workflow.yaml` order. Every stage except `final-check` uses the producing-stage loop below; Final Check runs `references/to-check.md`.
Run the skill scripts from this skill's directory.

After creating the workspace, give the user one short roadmap: this workflow has three approval checkpoints (Requirement, Plan, Report) and asks questions only for decisions that change behavior.

### Producing-stage loop

For each producing stage:

1. When the stage has upstream stages, confirm every upstream gate is complete: run `python3 scripts/check_verify.py --stage <upstream> <workspace>` for each, and check its approval per `references/approval-record.md`.
2. Do the stage work from its reference and the templates in `assets/`.
3. Record the producing agent and model with `python3 scripts/record_actor.py <workspace> --stage <stage> --written-by "<agent> / <model>"`.
4. Run `python3 scripts/check_plan.py --stage <stage> <workspace>` until it exits 0. Repeat the writer recording command with `--written-check "<check and actual result>"` to retain the writer’s evidence. Omit credentials.
5. Start a fresh-context subagent for each verifier the stage reference specifies. Give it only the workspace path, the files in `verify.guide` and `verify.input`, and the `verify.record` path. It writes the record and returns its verdict.
6. Act on the verdict per `references/verify/protocol.md`. Repeat steps 4-6 until the verdict is `pass`.
7. Run `python3 scripts/check_verify.py --stage <stage> <workspace>` and continue only when it exits 0. Record the verifier agent and model with `python3 scripts/record_actor.py <workspace> --stage <stage> --checked-by "<agent> / <model>"`.
8. If `approval: required`, ask the user, then record the approval with `scripts/record_approval.py` per `references/approval-record.md`.
9. Start the next stage only when this stage's gate is complete: an approval for an approval gate, a passing verify gate otherwise.

### Final Check

Run `references/to-check.md`. Record the report writer with
`scripts/record_actor.py <workspace> --stage final-check --written-by "<agent> / <model>"` and the reviewer or approver with `--checked-by "<agent> / <model>"`. The workflow ends only when the report is approved and `python3 scripts/check_state.py <workspace>` exits 0.

## Rules

- Change an approved artifact only through a Change Proposal (`references/change-proposal.md`).
- Engineering rules constrain implementation. They never change a business requirement. On conflict, report it and ask.
- On resume, the files are the state. Trust the artifact hashes and verification input hashes over conversation history.
- A missing input stops the stage; name what is missing.
- If the host cannot provide a fresh context, stop and say so.
