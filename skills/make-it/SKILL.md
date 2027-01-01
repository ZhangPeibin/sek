---
name: make-it
description: Implement approved plan-it tickets in dependency order with fresh agents, isolated worktree commits, and separate progress state.
disable-model-invocation: true
---

# Make It Workflow

Implement an approved plan-it planning workspace by scheduling tickets
in dependency order, coordinating fresh implementation and verification agents,
committing verified tickets separately, and recording progress outside the
approved planning artifacts.

This workflow references and adapts the `peibin-skills` `implement` skill's
behavior: worktree policy, unblocked confirmation, TDD at agreed seams,
risk-based verification, scoped review, commit, and safe ticket/tracker
handling, adapted so this repository's approved planning artifacts stay
immutable.

## Inputs

- Required: an approved `.sek/planning/<slug>/` workspace from
  `plan-it`.
- Optional: a single `TNNN` ticket identifier; without one, run all ready
  tickets by default.
- Follow `docs/agents/worktrees.md` and all applicable Team, Technology, and
  Project rules before changing files.

## Preflight

Run the skill's preflight helper from this skill's directory:

```sh
python3 scripts/preflight.py <workspace> [--ticket T001]
```

Stop before editing code if preflight is not `ok`. Report every problem.
Specifically stop when:

- the planning workspace is missing, stale, malformed, or not approved;
- the ticket has an unfinished `Blocked by` ticket;
- a spec has an unresolved open question;
- the ticket identifier is unknown;
- implementation state is unreadable or malformed.

## Workflow state

Implementation progress is stored separately in
`metadata/implementation.json`; never edit approved planning files, ticket
checkboxes, approvals, or their hashes. Use the helper scripts in
`scripts/`:

- `implementation_state.py`: show/init/resume/set-phase/presented/confirm/reject state
- `workflow.py`: ready-ticket scheduling, verifying, retry/stop transitions
- `worktree.py`: policy-safe worktree setup and per-ticket commits
- `report.py`: confirmation-ready implementation report

State records UTC workspace and ticket start times, verification start times,
finish times, per-ticket update times, the implementer and verifier agent name
and model, and an append-only event history. Mark a ticket `in-progress`, then
`verifying` before applying a verification result; a pass marks it `verified`,
a first failure returns it to `pending` with incremented attempts, and a later
failure marks it `failed`. Confirm or reject the report records the matching
event. When marking `in-progress`, pass the implementer's agent name and model
with `--agent <name> --model <model>`; when marking `verifying`, pass the
verifier's. If the host does not expose the model, pass the agent name only.

When the project already specifies specialist reviews, record each configured
role once with `python3 scripts/implementation_state.py <workspace> configure-reviewer <role> --duty "<responsibility>"`.
For each actual outcome, append
`python3 scripts/implementation_state.py <workspace> record-review <role> <passed|failed|not-entered>`.
Add `--agent <name>`, `--model <model>`, `--note "<checks and findings>"` and
`--next-step "<action>"` only where supported by the evidence. Use
`not-entered` without an actor only when non-entry is explicit. Leave roles
without evidence unrecorded after configuration. For a ticket-specific review,
include `--ticket TNNN` on both commands. Omit it for workspace reviews.
These commands record evidence only and do not schedule reviews or change gates.

If no state exists, initialize it with all planning ticket ids. On resume, keep
`verified` tickets, reset every non-verified ticket including `verifying` to
`pending` with zero attempts, preserve the workspace start time and existing
events, append pending-reset events plus the resume event, and continue
remaining ready work without repeating verified tickets or their commits.
Legacy state without timing or events stays readable and is never backfilled
with invented history.

After preflight run `python3 scripts/implementation_state.py <workspace> resume`
for an existing run. Inspect the returned state before scheduling anything.
If all planning tickets are verified, skip the entire ticket loop, including
worktree creation and commits. Stop on confirmed completion or a final
`report_rejected` event. If `awaiting_confirmation` is true, show the saved
report again and wait for an explicit decision without rerunning checks.
Otherwise, including on `failed`, go directly to final integration in the
existing task worktree. Never repair product code during this retry.

## Reading a ticket

Both the implementer and the independent verifier must open the ticket’s
declared Spec and confirm its Feature matches Parent Feature. Look up each
Acceptance Criteria checkbox ID in that Spec’s Acceptance Criteria and use
its outcome and demonstration with the ticket’s Testing Strategy. For legacy
tickets, use Requirements for the IDs and retain the full acceptance text
and checkbox progress. Stop and report the ticket, Spec and ID on missing
or conflicting evidence. Never borrow the same ID from another Spec.
Route approved artifact changes through plan-it’s
`../plan-it/references/change-proposal.md` for an explicit user decision.

## Coordinator loop

1. Compute ready tickets from `Blocked by` edges and verified state. Process
   tickets one at a time; ties use ticket-id order. With a supplied ticket id,
   only that ticket may run.
2. Set the selected ticket `in-progress` and record the implementer agent name
   and model with `set-phase TNNN in-progress --agent <name> --model <model>`.
3. Start a **fresh implementer agent** for that ticket. Give it only
   self-contained inputs: workspace, ticket, its spec, relevant code-plan
   boundary, applicable rules, worktree/branch, current state, completed
   blocker results, and explicit scope limits. Never pass prior conversation
   history.
4. The implementer follows worktree policy, uses test-first development at
   seams agreed in the spec Testing Decisions or ticket Testing Strategy, does
   not add a new seam without asking the user, implements only the ticket, and
   runs focused checks. It must not modify approved planning artifacts.
5. Start an **independent fresh verifier agent** for the ticket. It checks the
   acceptance criteria, changed behavior, and actual test evidence and returns
   pass or fail without fixing code. Mark the ticket `verifying` with the
   verifier's `--agent <name> --model <model>` before applying its verdict.
   Include the implementer’s actual focused checks and outcomes in `--implementation-check`
   at this handoff. Record the verifier’s own acceptance checks and outcomes
   with `--note` on the result transition or `note` in `apply_ticket_verification`.
   For each check, name the AC ID, the behavior exercised, and the observed
   outcome. Include the relevant test or command when available. On a retry,
   say which failure was retested and what changed. A test count alone does
   not describe the check. Distinguish checks not run from passing checks.
   Keep each attempt separate, omit credentials, and never infer results from
   the spec or the implementer’s report.
6. On pass, commit the ticket changes separately on the task branch. On fail,
   start a new fresh implementer for one retry; if verification fails again,
   mark the ticket and overall status `failed`, stop, and report.
7. If implementation discovers a missing spec, unresolved design question,
   requirement/rule conflict, blocker, or scope change, mark the ticket and
   overall status `blocked`, stop immediately, and ask the user. Do not retry
   automatically and do not edit the planning documents.
8. Continue until all processed tickets are verified or the workflow stops.

Never run multiple agents concurrently in the same worktree in the first
version. If the host cannot provide fresh contexts for implementers and
verifiers, stop and say so.

## Worktree and commits

Before changing files, read and follow `docs/agents/worktrees.md`. Use one
worktree and task branch per planning workspace under `.worktrees/<slug>`.
Run `git worktree list`; repair stale/prunable entries with
`git worktree repair` and stop if repair cannot resolve them. Never overwrite,
delete, or silently replace a worktree. Reuse a path only for the same task.

Commit each verified ticket separately with the repository's Conventional
Commit convention. Do not create a pull request, merge, or update GitHub
issues. If a Git operation fails, stop and report it.

## Final verification, report, and confirmation

When every planning ticket is verified, start one fresh final integration
verifier/reviewer. Require independent execution of all project-required full
checks and review of the aggregate scoped diff against the task base. Require
the commands, results, and review findings. Do not reuse earlier evidence,
modify files, start an implementer, retry automatically, or commit. If checks
cannot run, record their names and reasons under `not_run`.

For both success and failure call `workflow.apply_final_verification` from
`scripts/` with the current loaded state, `workspace` as a Path, `changed_files`
from the aggregate diff, `blockers` including conflicts, and `limitations`.
Derive `required_checks` from project instructions independently of the results.
Supply `verification` as lists keyed by `passed`, `failed`, and `not_run`. Use
exact command strings for passes and `command: reason` for other outcomes.
Supply `review="passed"` only
for a successful aggregate review, a description for findings, or `None` for
missing review. Include the actual final verifier's name in `integration_actor`
and any recorded remediation or follow-up in `next_step`. Omit either optional
argument when unknown. Use single-line entries without credentials or control
characters throughout the report. The helper saves state and writes the current report to
`reports/implementation-report.md` with ticket phases, commits, and passed/failed/not run outcomes.

1. Read the newly written report and present it in full to the user. On
   `failed`, explain the cause and stop. On generation, save, or display
   failure, identify the failed step and stop without acknowledging display,
   using an earlier report, or requesting confirmation.
2. Only on `present-report` and after successful user-visible presentation,
   run `python3 scripts/implementation_state.py <workspace> presented <report_sha256>`
   with the digest returned in the updated state. Stop on error. Wait for an
   explicit user decision on this exact report.
3. Only on explicit acceptance run `python3 scripts/implementation_state.py <workspace> confirm`.
   On rejection run the same command with `reject` instead of `confirm` and
   stop automatic changes. Handle requested revisions separately.

## Reporting rules

Report only executed checks as passed. Name every failed or not-run check and
its reason. Report actual changed files, commits, blockers, and limitations.
Never claim completion before the user confirms the final report.
