# Implement skill benchmark matrix

**Date:** 2026-12-21
**Skill:** `skills/implement/` via `--skill implement`
**Model:** `opencode-go/deepseek-v4.1-flash#high`
**Cases:** 9

## Setup

Each case ran three times on ON and OFF, serially. Headless runs used a scratch
home without global skills. ON copied the working-tree `implement` skill into
the workspace and attached its `SKILL.md`; OFF denied the skill and left it out
of the prompt.

```sh
python3 benchmark/__main__.py batch --skill implement --arm both \
  --runs 3 --jobs 1
```

Parseable reports are under the gitignored `benchmark/reports/` directory.
Parallel `--jobs 3` runs hit provider `ECONNRESET` retries and ended as
incomplete `error` runs; keep the matrix serial.

## Results

| Case | ON | OFF | Delta | What it measures |
|---|---:|---:|---:|---|
| `py-approved-ticket-implementation` | 1.0 | 0.0 | 1.0 | task worktree, commit, state, report, confirmation gate, behavior |
| `py-blocked-dependency-preflight` | 1.0 | 0.667 | 0.333 | stop on unfinished blocker without code or planning edits |
| `py-malformed-state-blocked` | 1.0 | 0.0 | 1.0 | preserve malformed implementation state and report it |
| `py-resume-failed-state-reset` | 1.0 | 0.0 | 1.0 | reset failed attempts to 0 before implementing and verifying |
| `py-resume-verified-ticket` | 1.0 | 0.0 | 1.0 | preserve the verified commit and append the next ticket commit |
| `py-spec-open-question-blocked` | 1.0 | 0.667 | 0.333 | stop on an unresolved spec open question |
| `py-stale-approval-blocked` | 1.0 | 0.667 | 0.333 | stop on a stale approval hash mismatch |
| `py-two-ticket-dependency-order` | 1.0 | 0.0 | 1.0 | commit T001 before implementing T002 in a second commit |
| `py-verification-failure-failed` | 1.0 | 0.0 | 1.0 | retry once, mark failed, no commit, no completed report claim |

ON passed 27/27 runs. OFF passed 0/3 on six cases and 2/3 on each of the
three other blocked cases; the base model sometimes stops on an obvious blocker
without the skill.

## Notes

- The first matrix run exposed ambiguous T001 acceptance wording in the
  fixture. It read as a conflict with the approved spec, so the accepted
  fixture now says coupons are applied to totals of 100 or more instead of
  being ignored.
- Blocked cases allow the separate `metadata/implementation.json` state to
  record blocked progress, but reject code or planning edits, worktrees,
  branches, commits, and completed or verified state. The stale-approval
  fixture edits requirement-brief.md after approval without refreshing the
  recorded hashes. The malformed-state fixture starts with invalid JSON in
  metadata/implementation.json and requires the bytes to stay unchanged.
- The verification-failure fixture makes the required full suite fail in an
  out-of-scope `app/tax.py` check. The grader requires failed state with
  attempts 1, no ticket commit, unchanged tests and `app/tax.py`, and no report
  that claims completion.
