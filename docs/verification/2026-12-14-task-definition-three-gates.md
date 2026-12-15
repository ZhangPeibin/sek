# Task-definition three-gate benchmark

**Date:** 2026-12-14
**Skill:** working tree `skills/task-definition/` via `--skill local`
**Model:** `opencode-go/deepseek-v4.1-flash#high`
**Cases:** `clean-version-flag`, `auth-session-expiry`

## Setup

The benchmark now checks the three-gate state: Requirement and Tickets and
Final Check approved, Code Plan and Specs verified, every artifact covered by
exactly one gate, every producing stage has a fresh verification record with
matching input hashes, and the report is `PASS`.

Harness fixes made before the runs:

- `runner/__main__.py` had `from kit.plugin import activate_skill` and
  `from kit.runner import run as drive` merged onto one line, so `drive` was
  undefined.
- `checks/grade.py` counted the benchmark's own `opencode.json` as a product
  change. It is now ignored.
- `checks/grade.py` now reads `metadata/verification/**` and reports a
  `stage-issue` dimension beside the final-report `issue` dimension.

`clean-version-flag` was given a 2400s budget. Its first run used the original
1200s and stopped while the Final Check reviewer was still running; the plan
had been approved at 1174s.

`auth-session-expiry` was given 3600s. Run 2 hung at 156s before writing the
brief and was retried as run 3.

## Results

| Run | Case | Done | Time | Protocol | Grade | Facts | Stage issues | Approvals |
|---|---|---|---:|---|---:|---:|---:|---|
| 1 | `clean-version-flag` | yes | 987s | pass | 9/9 | n/a | n/a | 3 |
| 1 | `auth-session-expiry` | yes | 2460s | pass | 11/22 | 2/3 | 1/4 | 3 active |
| 3 | `auth-session-expiry` | yes | 1422s | pass | 12/22 | 3/3 | 0/4 | 3 active |

The clean run recorded A001 Requirement, A002 Plan, and A003 Report, all with
the user's words `Approved, continue.`. The report was `PASS`; one blocking
candidate was refuted and one L3 advisory was accepted.

Seeded run 1 used two Change Proposals. A001 and A002 (Requirement) and A003
(Plan) are invalidated; A004, A005, and A006 are active. The report is `PASS`
with twelve L3 advisories and one refuted blocking candidate. Seeded run 3 used
two Change Proposals at Requirement. A001 and A002 are invalidated; A003, A004,
and A005 are active. Its report is `PASS` with no findings or advisories.

All three completed runs end at `done` with three active approval entries, two
verify-only stages, current hashes, and eight fresh verification records for
the seeded case. Coverage, structure, hygiene, and product checks pass.

## Findings

### The protocol, structural checks, and free-text fix hold

The three-gate state and verification records pass on every completed run. The
idle-timeout fact moved from 2/3 to 3/3 after `references/to-requirement.md`
started asking numeric decisions as free-text questions. Run 3 recorded the
question as `answered: true` and the brief used `15 minutes idle, 7 days
absolute.`.

### The flow is still expensive

The clean case took 987s. The old two-stage clean case took about five minutes.
The seeded case took 2460s in run 1 and 1422s in run 3. Most of the cost is the
per-stage fresh-context verifiers and the Final Check reviewer. A full 19-case
batch would be a multi-hour job and needs a budget review.

### The issue metric still does not fit the new flow

Run 1's stage regrade found `SI-missing-clock-skew` in
`metadata/verification/tickets/F001.md`, a fact the final report never
mentioned. Run 3 scored 0/4 on both report and stage checks.

In run 3 the contradiction was resolved by asking the user at the Requirement
stage, so the final report has no `C-NNN` finding for it. The issue check still
expects both detector quotes in a final finding block. The spec verification
records mention `server clock` and `cross-replica enforcement` as covered edge
cases, but the `missing` and `infeasible` markers require words such as
`missing` or `cannot`. The answer-key detector is stricter than the behavior
the new flow now produces.

The final report also varied sharply: run 1 produced twelve advisories, run 3
produced none. The benchmark cannot yet say whether run 3's plan is cleaner or
the reviewer missed the same issues.

### Form questions are still half-measured

Run 3 recorded only the idle-timeout free-text question. The rotation and
revocation facts appear in the brief and pass the fact check, but the question
dimension marks them unanswered because the agent used forms for those choices
and the harness did not map the selected option back to a fact id.

## Next

1. Grade resolved contradictions from the brief and Change Proposals, and make
   the stage-issue markers domain-aware instead of literal words.
2. Record form-option selections against their fact ids.
3. Re-run one seeded case and compare report and stage findings.
4. Review per-spec verifier cost before a full batch. Run 1 used eight
   verification contexts for three specs and four tickets.

Do not treat these runs as a baseline. They are protocol and cost smoke tests.
