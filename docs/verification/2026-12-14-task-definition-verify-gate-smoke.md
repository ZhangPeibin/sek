# Task-definition Spec verification smoke test

**Date:** 2026-12-14
**Scope:** one Spec verification gate in a fresh context
**Workspace:** a one-Feature login fixture matching the clean fixture in `tests/test_task_definition_checks.py`

## What ran

The agent wrote `code-plan.md` and `specs/F001-login.md`, then gave a fresh subagent only:

- `code-plan.md`
- `specs/F001-login.md`
- `references/verify/protocol.md`
- `references/verify/spec.md`

The subagent was told not to read the conversation, the state file, other Specs, tickets, or an existing verification record. It wrote `metadata/verification/specs/F001.md` and returned one line.

## Result

Verdict: `fix`.

- **L2:** The Spec says `Sessions expire after 15 minutes idle` but its State Transitions only define `anonymous --valid credentials--> signed-in`. The signed-in exit is missing. The Code Plan carries the same rule as a global constraint. The correct fix is determined by the Spec's own business rule and the plan constraint, so the finding is L2 and does not ask the user.
- **L3:** AC-01 names the entry surface rather than the evidence of its outcome. The login screen is where credentials are entered; it cannot show that the workspace opened. Recorded, not blocking.

`check_verify.py --stage specs --feature F001` exited 0. The record named the correct stage and Feature, listed exactly the two input files with current hashes, and had a `fix` verdict with an L2 and an L3.

## What this proves

- The verifier used only the chosen input slice.
- The stage guide is self-contained: `protocol.md` plus `spec.md` were enough to run the gate.
- The record format parses, and the input hashes match.
- The verifier assigned levels: the structural gap is L2, the clarity point is L3.
- An L2 verdict is a valid gate result that the author must fix and re-verify, with no user question.

## What this does not prove

- A full five-stage run with the three approval gates.
- The author fixing the L2 finding and the second fresh-context verification.
- A live Final Check with the three reviewers.
- The benchmark. That is a separate follow-up; the harness still expects the older approval gate.

The full test suite and the linter cover the scripts and the skill file structure. The benchmark follow-up covers the end-to-end agent run.
