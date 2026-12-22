# Final Check

**Goal:** Check that the whole chain closes and matches the recorded approvals, then produce a report the user approves. This stage writes only the report.

## Input

- `requirement-brief.md`, `code-plan.md`, `specs/**`, `tickets/**`.
- `metadata/verification/**`.
- `metadata/workflow.yaml` and its approval entries.

Give each reviewer only its angle's artifact slice.

## Process

### 0. Inventory

List every Feature, Spec, and Ticket against the Code Plan and stage artifact lists. A missing artifact is a blocking finding; with no artifacts, the result is `CANNOT REVIEW`, never PASS.

### 1. Freshness

Run:

```sh
python3 scripts/check_plan.py --stage all <workspace>
python3 scripts/check_verify.py <workspace>
```

All verifications must pass with matching input hashes; a stale record sends work back to its stage.

### 2. Scale and independence

| Plan | Review |
|---|---|
| at most 1 Spec and at most 3 Tickets | one fresh-context reviewer applies all three angles |
| anything larger | three fresh-context reviewers, in parallel when the host allows subagents |

Record the scale and the independence the host provided in the report.

### 3. Run the reviewers

Run reviewers per `references/reviewers.md`: coverage, contradiction, scope. A small plan uses one pass with all three angles.

### 4. Synthesize

Follow `references/synthesizer.md` for merging, severity, and blocking candidates.

### 5. Validate blocking findings

Validate each blocking candidate per `references/synthesizer.md` with a reviewer that did not raise it: a refuted finding goes to the Refuted table, a disputed one becomes advisory. A small plan may use the single-pass reviewer.

### 6. Handle L1 findings

Every confirmed blocking finding here is L1. Write a Change Proposal per `references/change-proposal.md`.

### 7. Write and approve the report

Write `reports/consistency-report.md` from `assets/consistency-report.md`. Show the `Approval: Report` prompt from `references/approval-record.md` (result, blocking findings, advisory count) and record approval per that reference.

When the report is approved and `metadata/workflow.yaml` says `publish: github`, run:

```sh
sek publish github --workspace <requirement-slug>
```

Show the created, updated, and closed issues. Publishing mirrors the files and never replaces an approval; files under `.sek/planning/<slug>/` stay the source of truth.

### 8. Exit

Close the workspace per `references/approval-record.md` Completion. If any stage is not `approved`, stop and name the open stage. When a condition fails, say which one and what would close it.

Show the workspace path, artifact counts, and report path. Name implementation as the next step, then stop before starting it.

## Rules

- A reviewer that times out, returns no checklist, or returns only "no problems found" did not finish; the review is incomplete, never passed.
- The stage scripts check local validity; this stage checks what spans artifacts: contradictions across Specs, whole-chain coverage, orphan artifacts, cycles, and approval completeness.

## Output

`reports/consistency-report.md`.
