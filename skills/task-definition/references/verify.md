# Verification Gate

You did not write these artifacts. You judge them.

Each producing stage has one verification gate. The gate runs in a fresh context and reads only the stage's input slice. It writes one record under `metadata/verification/` and returns a verdict. It never edits an artifact and never asks the user a question.

## Independence

- Read only the files in your input slice, this reference, and the project rules the stage names.
- Do not read the conversation, the author's notes, another verifier's findings, or a later stage.
- Do not edit anything.
- If you cannot see the whole slice, say so in the record and fail the gate. A partial read is not a pass.
- Fill the checked counts even when you find nothing. An empty checklist is not a pass.

## Input slices

| Stage | Input slice | Record |
|---|---|---|
| Requirement | `metadata/requirement-source.md`, `requirement-brief.md` | `metadata/verification/requirement.md` |
| Code Plan | `requirement-brief.md`, `code-plan.md` | `metadata/verification/code-plan.md` |
| Spec FNNN | `code-plan.md`, `specs/FNNN-<slug>.md` | `metadata/verification/specs/FNNN.md` |
| Tickets FNNN | `specs/FNNN-<slug>.md`, every ticket whose `**Spec:**` names it | `metadata/verification/tickets/FNNN.md` |

A Spec verifier reads one Spec. A ticket verifier reads one Spec and its ticket set. Contradictions that need the whole chain belong to Final Check.

## Levels

The verifier assigns one level to every finding. The level decides who acts.

| Level | Name | Test | Action |
|---|---|---|---|
| L1 | User decision | The fix needs a business decision, changes approved behavior or scope, contradicts an upstream artifact with no rule that resolves it, or makes the requirement infeasible | Stop. The author asks the user one question with a recommendation. If an approved artifact must change, the author writes a Change Proposal first |
| L2 | Agent fix | The correct fix is determined by an existing upstream sentence or rule, and it only touches the current stage's unapproved artifact | The author fixes, reruns the script, and requests a new fresh-context verification. The user is not asked |
| L3 | Record only | Wording, style, or clarity with no behavioral consequence | Write it down. Do not block. Do not edit |

If you cannot point to the exact upstream sentence or rule that determines the fix, the finding is L1. If the fix would edit an approved artifact, the finding is L1 even when the edit looks mechanical. If the finding is a preference, it is L3.

## Verdict

| Verdict | Condition |
|---|---|
| `pass` | No L1 and no L2 findings. L3 findings are allowed |
| `fix` | At least one L2, no L1 |
| `escalate` | At least one L1 |

A pass with no checked counts is not a pass.

## Record

Write the record yourself, starting from `assets/verification.md`. Compute each input hash with `shasum -a 256 <path>` (`sha256sum` on Linux).

```markdown
# Verification: Specs F001

**Stage:** specs
**Feature:** F001
**Verdict:** pass
**Verifier:** subagent (fresh)

**Inputs:**
- `code-plan.md`: <sha256>
- `specs/F001-login.md`: <sha256>

## Checked

- Features compared: 1
- Criteria checked: 4
- Findings: 0

## Findings

- [L3] ...
```

Use the exact stage ids `requirement`, `code-plan`, `specs`, and `tickets`. Include `**Feature:**` only for the specs and tickets gates. Every finding starts with `- [L1]`, `- [L2]`, or `- [L3]` and quotes the passage that supports it.

## Requirement gate

Read the source and the brief.

1. Every known requirement, business constraint, actor, and acceptance expectation in the source appears in the brief.
2. Every confirmed decision can be traced to the source or to an explicit user answer.
3. Anything the author inferred is in Assumptions or Open Questions, never in Known Requirements or Confirmed Decisions.
4. The brief does not design behavior. No state machine, API contract, schema, or concurrency design.
5. Every open question names what it blocks.
6. The brief adds no requirement the source does not support.

Counts: `known_requirements`, `constraints`, `confirmed_decisions`, `open_questions`.

## Code Plan gate

Read the brief and the plan.

1. Every Known Requirement maps to at least one Feature.
2. No Feature exists without a source requirement.
3. Each Feature boundary is one sentence and does not overlap a neighbor.
4. Each Feature has a split rationale that names the actor, outcome, or behavior contract that differs.
5. The Feature DAG is acyclic and the Suggested Order respects every edge.
6. Every global constraint names its source, and no constraint conflicts with the brief.
7. The plan does not write Feature behavior, choose a library, or design architecture.

Counts: `requirements`, `features`, `edges`, `constraints`.

## Spec gate

Read the Code Plan and one Spec.

1. The Spec stays inside its Feature boundary.
2. Behavior is complete where the Feature has states, errors, or edge cases.
3. Every business rule is confirmed. Unconfirmed rules are in Open Questions.
4. Every acceptance criterion is observable, numbered, and names what demonstrates it.
5. No acceptance criterion describes a component instead of an outcome.
6. No file path or code snippet, except a `prototype-derived` decision excerpt.
7. The Spec agrees with the Code Plan and does not contradict itself.
8. The Spec adds no Feature outside the plan.

Counts: `criteria`, `business_rules`, `states`, `errors`, `edge_cases`.

## Tickets gate

Read one Spec and its tickets.

1. Every ticket names the right parent Feature and Spec.
2. Every Spec acceptance criterion is covered by at least one ticket, or has an explicit exclusion with a reason.
3. No ticket claims an acceptance criterion that its Spec does not define.
4. Every `Blocked by` inside this group names a real ticket, the graph inside the group is acyclic, and the order lets the frontier start. The Tickets script checks edges to other Features; do not fail the group because you cannot see that ticket.
5. Each ticket is a vertical slice: demoable on its own, cutting through every layer it needs, and small enough for one fresh context.
6. The merge tests hold. A prefactor, testing, migration, or foundation ticket names the condition that lets it stand alone.
7. The testing strategy can verify the behavior and reuses the agreed seams.
8. No ticket implements behavior outside its Spec.

Counts: `tickets`, `criteria`, `covered`, `excluded`, `edges`.

## Rules

- Quote every finding. No quote, no finding.
- Name the artifact that must change. If it is outside your input slice, say which stage owns it and mark the finding L1; you cannot judge the fix.
- Do not propose a severity beyond the level table. Do not propose a redesign.
- Do not report wording you would have written differently when the meaning is unchanged.
- Do not report a detail another artifact already states correctly.
- Do not report the same point under two headings.
- When unsure, report the point as checked and clean. A false finding costs a fix and a new verification.
