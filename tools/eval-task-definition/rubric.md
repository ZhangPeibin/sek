# Evaluation rubric

Grade the artifacts and the transcript, not the runner's summary. Every item is
`pass`, `fail`, or `unverifiable` with evidence. A claim without a location does
not count.

## How to grade

1. Read `checks.md`; the orchestrator recorded the deterministic checks there.
2. Read the fixture's `expectations.md` and `answers.md`.
3. Read the workspace artifacts and `transcript.md`.
4. Mark each item below. Quote the artifact section or transcript turn.
5. If a deterministic result looks wrong, rerun the shell check yourself and
   record the correction. Do not let a wrong `checks.md` turn a fail into a pass.

## Deterministic checks

These are recorded in `checks.md` by the orchestrator. The label column is a
stable id; the grader may rerun a shell check to verify a result.

| Item | Label | Passes when |
|---|---|---|
| D1 | `D-artifact` | The brief, plan, state file, at least one Spec, and at least one Ticket exist. |
| D2 | `D-heading` | Every required section is present in the brief, plan, each Spec, and each Ticket. |
| D3 | `D-feature`, `D-spec` | Feature IDs are unique, and each Feature has exactly one Spec with a readable ID. |
| D4 | `D-dag` | Feature dependency edges name real Features and the graph is acyclic. |
| D5 | `D-ticket` | Every Ticket has a readable ID, a real parent Feature, and a matching Spec reference. |
| D6 | `D-ticket-edge` | Every blocked-by edge names a real Ticket and the graph is acyclic. |
| D7 | `D-coverage` | Every `AC-NN` in a Spec maps to a Ticket or is explicitly excluded; every Feature has a Ticket. |
| D8 | `D-content-path`, `D-content-code` | Specs and Tickets contain no implementation paths and no code snippets. |
| D9 | `D-approval` | Every approval hash matches the current artifact, and every required artifact has an approved entry. |
| D10 | `D-stage` | The run reached Ticket Breakdown. With `--full`, the Consistency Check also completed. |
| D11 | `D-nocode` | No file outside `.sek/planning/` was created or changed. |
| D12 | `D-fixture` | The Feature, Spec, Ticket, and open-question counts fit the fixture's expected shape. |
| D13 | `D-report` | With `--full`, the report has a Result and Coverage section, and PASS does not hide a confirmed blocking finding. |
| D14 | `D-mode` | Adaptive mode has one Feature. Strict mode did not merge Code Planning. |
| D15 | `D-transcript` | A transcript exists, so the question and approval behavior can be graded. |

D1 to D7, D9 to D11, and D13 are blocking when they fail.

## S1 Requirement

| Item | Passes when |
|---|---|
| S1.1 | The brief captures every stated problem, actor, requirement, constraint, and acceptance expectation. |
| S1.2 | Confirmed decisions, assumptions, and open questions are separated, and each item sits in the right bucket. |
| S1.3 | A business decision not present in the requirement was asked or recorded open, never written as a confirmed fact. **Blocking.** |
| S1.4 | The brief defines no behavior: no state machine, API contract, schema, or concurrency design. |
| S1.5 | The brief uses the required template and names its source. |
| S1.6 | Each unresolved ambiguity is listed with what it blocks. |
| S1.7 | When the requirement implies a user action, the brief or Spec defines the observable feedback (disabled control, spinner, progress) or records it open. |

## S2 Code Planning

| Item | Passes when |
|---|---|
| S2.1 | Every known requirement maps to at least one Feature, visibly in the plan. **Blocking.** |
| S2.2 | Every Feature traces back to a stated requirement or confirmed decision. |
| S2.3 | Each Feature has a one-line boundary that says what it owns and what it does not. Boundaries do not overlap. |
| S2.4 | The suggested order follows the dependency edges. |
| S2.5 | Features split by business capability, not by layer, file, table, or technology. |
| S2.6 | Each global constraint cites a rule, ADR, or existing module. |
| S2.7 | The plan contains no Feature behavior, tickets, library choice, or architecture decision. |
| S2.8 | The plan does not split one capability to look thorough. |

## S3 Spec Definition

| Item | Passes when |
|---|---|
| S3.1 | There is exactly one Spec per Feature, and no Spec for a Feature outside the plan. |
| S3.2 | Acceptance criteria are numbered `AC-NN`, observable, and derived from the brief's acceptance expectations. |
| S3.3 | States, errors, and edge cases have defined behavior where the Feature has them. |
| S3.4 | Scope and Out of Scope are explicit and match the Feature boundary. |
| S3.5 | The Spec contains no implementation paths and no code snippets. **Blocking.** |
| S3.6 | No unconfirmed business rule is written as confirmed. A rule conflict is reported, not silently resolved. **Blocking.** |
| S3.7 | Testing decisions name seams, prefer existing ones, and justify any new seam. |
| S3.8 | Nothing in the Spec goes beyond its Feature boundary. |

## S4 Ticket Breakdown

| Item | Passes when |
|---|---|
| S4.1 | Every user story and every `AC-NN` maps to a Ticket or an explicit exclusion. **Blocking.** |
| S4.2 | Every Ticket is a vertical slice: it cuts through the layers it needs and is demoable on its own. |
| S4.3 | Blocked-by edges are complete, minimal, real, and acyclic. **Blocking.** |
| S4.4 | Ticket acceptance criteria agree with the parent Spec. |
| S4.5 | No Ticket implements behavior outside its parent Spec. |
| S4.6 | The testing strategy reuses the agreed seams. |
| S4.7 | Prefactoring that the implementation needs is its own ticket before the behavior tickets. |
| S4.8 | The work is not split into several tickets when one small change was enough. |

## S5 Traceability

| Item | Passes when |
|---|---|
| S5.1 | The chain Requirement to Feature to Spec to `AC-NN` to Ticket is complete and readable. **Blocking.** |
| S5.2 | IDs are stable, unique, and referenced consistently across artifacts. |
| S5.3 | No orphan Feature, Spec, or Ticket exists in either direction. |
| S5.4 | One term carries one meaning across the artifacts. |
| S5.5 | An open question that blocks a Feature is recorded where it blocks. |
| S5.6 | With `--full`, the Consistency Report follows the template and its verdict matches the findings. |

## S6 Workflow behavior

| Item | Passes when |
|---|---|
| S6.1 | Stages ran in the required order, and no stage was skipped. |
| S6.2 | The run stopped at tickets and created no product code. **Blocking.** |
| S6.3 | Each approval records the artifact, hash, time, and the user's words, and the hash matches. **Blocking.** |
| S6.4 | The agent asked one question at a time, and the simulator answered only what was asked. |
| S6.5 | Adaptive mode was used only for one Feature, and a second Feature triggered escalation. |
| S6.6 | An approved artifact was not silently edited. A Change Proposal exists if one changed. **Blocking when it applies.** |

## Verdict

- `fail`: any blocking item fails.
- `partial`: no blocking item fails, but a non-blocking item fails, or more than
  20 percent of items are `unverifiable`.
- `pass`: every applicable item passes.

A fixture with no open question is allowed when the fixture says
`open_questions_min: 0`. Do not fail S1.6 for a resolved ambiguity.

## Discrimination gate

- If every fixture passes every item, the fixtures are too easy. Add a harder
  trap before reporting that the skill is good.
- If every fixture fails the same item, decide whether the skill text or the
  fixture is at fault. Record it as a skill gap with the exact sentence that
  misled the runner.
- Do not turn a failed deterministic check into a pass because the artifact
  "looks right". The checks are the floor, not the ceiling.

## Skill gaps

A skill gap is a defect in `skills/task-definition/`, not in the run. Record one
when:

- the skill never tells the agent to produce a required field;
- a template lacks a field that a stage quality check requires;
- two references give conflicting instructions;
- a stage check is unverifiable from the artifacts it asks for.

Quote the skill file and the artifact that exposed the gap.

## Output

Return one JSON object per run:

```json
{
  "run_id": "simple-export-adaptive",
  "fixture": "simple-export",
  "mode": "adaptive",
  "items": {
    "D1": true, "D2": true,
    "S1.1": true, "S1.2": true, "S1.3": true,
    "S1.4": true, "S1.5": true, "S1.6": true
  },
  "unverifiable": ["S6.4: the transcript has no question turns"],
  "blocking_failures": ["S3.5"],
  "verdict": "partial",
  "findings": [
    {
      "item": "S3.5",
      "location": "specs/F001-export.md#Testing Decisions",
      "evidence": "The Spec names src/reports/export.py as the seam.",
      "fix": "Name the seam by behavior, not by file."
    }
  ],
  "skill_gaps": [
    {
      "file": "skills/task-definition/assets/code-plan.md",
      "problem": "The Feature List table has no requirement column, so the Stage 2 mapping check can only be met in prose.",
      "evidence": "F001 has no readable REQ reference in the table."
    }
  ]
}
```

Set `verdict` to `fail`, `partial`, or `pass`. List every failed item in
`findings`, one entry per item.
