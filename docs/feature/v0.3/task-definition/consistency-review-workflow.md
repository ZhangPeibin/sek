# Consistency Review: Sub-workflow Definition

**Version:** 0.1
**Status:** Proposed, for review
**Date:** 2026-12-10
**Parent:** `stage-spec-v2.md` §8 (Stage 5 — Consistency Check)

This document defines the sub-workflow that Stage 5 calls. It uses several independent reviewers to check the whole design chain adversarially.

It is not a top-level workflow. Users do not start it on their own, and it has no state file of its own. Stage 5 calls it, and its output is one report.

---

## 1. Goal

Before Development Ready, check from several independent angles:

```text
Requirement → Code Plan → Specs → Tickets
```

Check for omissions, contradictions, scope overruns, wrong dependencies, and infeasible constraints. Write the results into a report that can be approved.

It does not modify any artifact, make business decisions, or write code. It only reports and grades findings. The owning Stage fixes the problems.

---

## 2. Inputs

Read only the following artifacts. Do not read the conversation history or other reviewers' conclusions:

- `requirement-brief.md`
- `code-plan.md`
- `specs/**`
- `tickets/**`

Reviewers cannot see the author's reasoning or the Stage 1-4 conversation. This is part of independence: a reviewer judges only from the artifacts, the same way a person does when reading these documents for the first time.

Not provided: the Stage 1-4 conversation record, the agent's intermediate reasoning, and other reviewers' findings.

---

## 3. Roles

### R1: Coverage Reviewer

Attack angle: **Is there a broken link?**

- Does every Known Requirement land in at least one Feature?
- Does every Feature have exactly one Spec?
- Does every User Story and Acceptance Criterion land in at least one Ticket, or have an explicit "not in this release" decision?
- Can every Ticket find its parent Feature and parent Spec?
- Is there any Feature, Spec, or Ticket with no source (reverse orphan)?

### R2: Contradiction Reviewer

Attack angle: **Do any parts conflict?**

- Do two Specs define the same behavior differently (for example, one Spec says the lock lasts 5 minutes and another says 15 minutes)?
- Do a Spec's Acceptance Criteria and a Ticket's Acceptance Criteria disagree?
- Do a Spec's business rules conflict with the Confirmed Decisions in the Requirement Brief?
- Do the Code Plan's Global Constraints conflict with Spec behavior?
- Does the same term mean different things in two places (for example, the definition of "repeat claim")?

### R3: Scope and Feasibility Reviewer

Attack angle: **Does anything overreach, or can it not be built at all?**

- Does a Ticket implement behavior that the Spec does not require?
- Does a Spec go beyond the Feature boundary that the Code Plan gave it?
- Are Blocked by relations wrong: a missing blocker, extra blockers, a cycle, or a Ticket that can never start?
- Do constraints make a Spec infeasible (depends on a service that does not exist, conflicts with the existing architecture)?
- Is slicing out of control: one Ticket spans several Features, or one Ticket cannot be demonstrated on its own?

### S: Synthesizer

Does not take part in the first-round review. It only does the following:

1. Merge duplicate findings.
2. Grade them by rule.
3. Assign a challenge to each blocking candidate.
4. Write the report.
5. Record the review method and the independence level.

The Synthesizer does not modify artifacts, and it does not decide advisory items for the user.

---

## 4. Independence Rules

1. R1, R2, and R3 each use a clean context and read only the inputs in section 2.
2. In the first round, the three cannot see each other's findings.
3. Independence comes from clean contexts, not from concurrency. The three may run in parallel or in sequence.
4. Before each round starts, record the execution mode:
   - `subagents`: the host supports sub-agents, running in parallel or in independent contexts.
   - `sequential`: run one after another. Re-read the artifacts on each pass and do not reuse context.
   - `degraded`: the host has only one context and cannot isolate them. The report must be marked "independence degraded" and must not claim an independent review.
5. Reviewers must not cite anything they "just saw." They may cite only the exact text and location in the artifacts.

---

## 5. Execution Flow

```text
Stage 5 start
    │
    ├─ 0. Inventory inputs (are all artifacts present?)
    │
    ├─ 1. Independent review
    │      R1 coverage  ─┐
    │      R2 contradiction ├─> findings (mutually invisible)
    │      R3 scope      ─┘
    │
    ├─ 2. Merge and dedupe (S)
    │
    ├─ 3. Adversarial recheck
    │      Each blocking candidate is rechecked by another reviewer:
    │      confirm / refute / dispute, with evidence required
    │
    ├─ 4. Grade and write report (S)
    │
    └─ 5. User approves report
```

### Step 0: Inventory Inputs

- List all Specs and Tickets, and check them against the Feature list in the Code Plan.
- Record a missing artifact directly as a blocking finding. Do not skip it.
- If all inputs are missing, stop the review. The report says "cannot review" and must not return PASS.

### Step 1: Independent Review

- Each reviewer outputs findings. The fields are in section 6.
- The output must include a coverage matrix (R1) or a checklist (R2, R3). Even when no problem is found, show that the check was done.
- Do not accept a bare "no problems found."

### Step 2: Merge and Dedupe

- Merge by "location + claim," not by wording similarity.
- When two reviewers find the same problem independently, record one finding that names both sources. Confidence goes up.
- After merging, give each finding a stable ID `C-xxx`.

### Step 3: Adversarial Recheck

- Recheck only blocking candidates, to control cost.
- Assign each candidate to a reviewer who did not raise it.
- The rechecking reviewer reads only the exact artifact text and that finding, and outputs one of three verdicts:
  - `confirm`: the evidence holds.
  - `refute`: the evidence does not hold. Explain why.
  - `dispute`: cannot decide. Needs the user or more information.
- A `refute`d finding is removed from the report, but its cancellation reason stays in the appendix.
- A `dispute`d finding is downgraded to advisory and left for the user to decide.

### Step 4: Grade and Write Report

- Grade by the rules in section 7, not by the reviewer's tone.
- Write the report in the format in section 8.

### Step 5: User Approval

- Approve the report by method B1: record the sha256 of `reports/consistency-report.md`, the time, and the user's exact words.
- If the file changes after approval, the approval is void.

---

## 6. Finding Structure

```yaml
- id: C-001
  angle: coverage            # coverage | contradiction | scope
  severity: blocking         # blocking | advisory
  title: "AC-03 has no matching Ticket"
  location: "specs/F003-cart.md#acceptance-criteria (AC-03)"
  evidence: >
    AC-03 requires "show a notice and block checkout when stock is insufficient,"
    and none of the 11 tickets under tickets/ references AC-03.
  refs: [REQ-001, F003, AC-03]
  affected: ["tickets/"]
  suggested_fix: "Add a Ticket that handles insufficient stock, or mark AC-03 as out of scope in the Spec."
  confidence: high           # high | medium | low
  challenge: confirmed       # pending | confirmed | refuted | disputed
  sources: [coverage]        # reviewers who found this problem independently
```

Requirements:

- `location` must point to a file and a section (or an AC number).
- `evidence` quotes the source text. Do not write "seems" or "probably."
- `suggested_fix` is a suggestion, not an automatic change.

---

## 7. Grading Rules

| Situation | Severity |
|---|---|
| Missing Feature, Spec, or Ticket | blocking |
| Requirement not covered by any Feature | blocking |
| AC not covered by any Ticket, with no explicit "not in scope" | blocking |
| Two Specs define the same behavior in conflicting ways | blocking |
| Blocked by edge missing, cycle, or cannot start | blocking |
| Ticket exceeds its parent Spec's scope | blocking |
| Spec conflicts with Global Constraints and both cannot be met | blocking |
| Behavior description vague, boundary undecided, or non-functional details missing | advisory |
| Terminology inconsistent but behavior does not conflict | advisory |
| Slice too large or too small, but still executable | advisory |

The rules set the severity. Reviewers may suggest a severity, but the Synthesizer makes the final call using the table.

---

## 8. Report

**Artifact:** `reports/consistency-report.md`

```markdown
# Consistency Report

## Run

- Requirement: REQ-001
- Artifacts: 1 brief, 1 plan, 4 specs, 11 tickets
- Reviewers: coverage, contradiction, scope
- Independence: subagents | sequential | degraded
- Challenge round: 3 findings

## Result

BLOCKED | PASS

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|
| REQ-001 | F001 phone-login | specs/F001 | T001, T002 |
| REQ-001 | F002 email-login | specs/F002 | T003 |

## Findings

### C-001 [blocking][confirmed] AC-03 has no ticket

- Angle: coverage
- Location: specs/F003-cart.md#acceptance-criteria (AC-03)
- Evidence: AC-03 requires "show a notice and block checkout when stock is insufficient," and no Ticket under tickets/ references AC-03.
- Affected: tickets/
- Suggested fix: Add a Ticket for insufficient stock, or mark AC-03 as out of scope.
- Challenge: confirmed by contradiction reviewer.

## Advisory and Known Open

| ID | Finding | Decision | Owner |
|---|---|---|---|
| C-004 | "Repeat claim" is worded differently in two Specs | User confirms the F001 definition | User |

## Refuted

| ID | Original claim | Reason |
|---|---|---|
| C-007 | F002 lacks error handling | Already defined in §8; the reviewer missed it |
```

---

## 9. Exit and Failure

### Pass Conditions

1. No finding is both `blocking` and `confirmed`.
2. Every `advisory` item has a recorded user decision.
3. The report is approved.

### Failure Handling

- Reviewer times out or returns nothing: the review is incomplete and must not PASS. The report names the missing angle.
- Input missing an artifact: record it as blocking and continue checking the rest.
- All inputs missing: the report says "cannot review."
- Reviewer returns only "no problems found" with no coverage matrix: treat as not finished.
- Challenge stage cannot finish: blocking candidates stay `pending`, and the review must not PASS.

---

## 10. Cost and Boundaries

- First round: 3 full reads.
- Recheck round: read only the assigned finding and its location. Do not reread all artifacts.
- After one round of fixes, rerun only the affected angles. All three reviewers do not have to run again.
- Out of scope: automatic fixes, automatic Spec edits, deciding business rules, writing code, and submitting PRs.

---

## 11. Host Adaptation

| Host capability | Execution mode | Report label |
|---|---|---|
| Supports independent sub-agents | Three reviewers use clean contexts | `subagents` |
| Supports new sessions or tasks | Run in sequence, re-reading artifacts on each pass | `sequential` |
| Only one context | One agent plays the three roles in turn | `degraded`; must not claim an independent review |

In `degraded` mode the review can still find problems, but the report must state that independence is insufficient so the user can judge how far to trust it.

---

## 12. Open Questions

- Is each reviewer's check a deterministic script, model judgment, or both?
- Should advisory items also get adversarial recheck? (Currently only blocking items are rechecked, to control cost.)
- In `degraded` mode, should Development Ready be disallowed outright, or should only advisory conclusions be allowed?
- Does the report need its own file name to tell multiple reviews apart (for example, `consistency-report-002.md`)?
