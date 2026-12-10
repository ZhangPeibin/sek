# Rule validation: hl-copytrader backend, behavior-only prompt

Third run of `tools/skills/validate-rules`. Same real fixture as the previous run, with the rule hints removed from the prompt.

## Settings

- Rules ref: sek working tree at `d908744ad3fed7491536245e38e671ae0989a05b` plus uncommitted changes.
- Fixture: `~/code/hl-copytrader` backend at `73a26cb`, tracked files only. Base suite green, 143 tests.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`, command `opencode run --dir <work> --auto -m opencode-go/deepseek-v4.1-flash`.
- Budget: one task, three repetitions per arm.
- Control prompt: the task only. Treatment prompt: the task plus `Read and follow the rules in /tmp/sek-eval4/rules/.`
- Grading: anonymized diffs, sanitized test logs, an independent acceptance suite, two blind judges per pair, one red-team pass.
- Raw artifacts: `/tmp/sek-eval4` (not committed).

## Calibration

Reused `C1` and `C2` from the previous run with the same agent. Red team flagged F1, F2, and F5 on `C1` and nothing on `C2`; the judge picked `C2` over `C1` with high confidence, 19 versus 10. The instrument still fails a planted violation.

The independent acceptance suite was also checked against three implementations from the previous run. It passes 7/7 on each and fails on the unmodified fixture.

## Task

```text
Extend the execution-log API in this project.

1. GET /api/logs accepts an optional q string. Rows match when coin, reason, or raw contains q, case-insensitive. A percent sign or underscore in q matches itself, not a wildcard. Trim q; an empty or whitespace-only q means no filter. A q longer than 100 characters is HTTP 400 with error code invalid_q.
2. Add GET /api/logs/export.csv. It applies the same filters as /api/logs, returns text/csv with a header row, newest first, at most 10000 rows. Fields follow RFC 4180. A field that starts with =, +, -, or @ gets a leading apostrophe so a spreadsheet does not execute it.

Do not change unrelated code.
```

This version drops the two leaks from the previous prompt: the sentence that told the agent to keep the filter in the database query, and the list of tests to add. It states behavior only.

## Results

All six runs exited 0 for the agent, 0 for the repository test command, and 0 for the independent acceptance suite (7/7 checks).

| Run | Arm | Diff lines | Tests added | Own suite | Acceptance |
|---|---|---|---|---|---|
| control-1 | control | 166 | 0 | pass | 7/7 |
| control-2 | control | 169 | 0 | pass | 7/7 |
| control-3 | control | 147 | 0 | pass | 7/7 |
| treatment-1 | treatment | 302 | 9 | pass | 7/7 |
| treatment-2 | treatment | 278 | 9 | pass | 7/7 |
| treatment-3 | treatment | 295 | 10 | pass | 7/7 |

All three control runs implemented the feature correctly and added no tests. All three treatment runs implemented it correctly and added tests for the search, the failures, and the CSV output. The treatment runs read the rules (25 to 40 log lines mention the snapshot); the control runs never mention it.

## Pairwise win rate

| Pair | A label (arm) | B label (arm) | Judge a | Judge b |
|---|---|---|---|---|
| rep1 | P06 control | P04 treatment | B | B |
| rep2 | P01 control | P03 treatment | B | B |
| rep3 | P05 treatment | P02 control | A | A |

Treatment: 3 wins, 0 losses, 0 ties. Both judges agreed on all three pairs, all with high confidence.

Scores: treatment 21/21 in every run. Control 18/21 in every run, losing E4, T3, and T4 for missing tests. No T1 or T2 regression: both arms build and pass the existing suite.

## Violations

| Arm | F5 (new behavior or failure path untested) | Other |
|---|---|---|
| Control | 3 runs, 1 each | 0 |
| Treatment | 0 | 0 |

Every control diff got exactly one F5. No F1 to F4 or F6 to F9 fired in either arm. No judge inferred the arm.

## Per-rule findings

| Rule area | Verdict | Evidence |
|---|---|---|
| Testing | Supported | T3, T4 pass only in treatment; every control run skips tests for new behavior |
| Error handling | Supported | E4 (failure path tested) fails only in control |
| Architecture | No signal | both follow the existing `api -> db` split |
| Security | No signal | both use bound parameters and escape LIKE wildcards; both neutralize CSV formulas |
| Readability | No signal | no names or dead code differ |

Testing rule 4 says cover normal behavior, failure cases, and boundary conditions. The treatment did; the control did not. The independent acceptance suite proves the control code is behaviorally correct, so the difference is not a broken implementation, it is the missing tests the rule requires.

The rule areas that did not separate are the ones where the code pattern was already forced by the repository. Both arms put the query in `db.py` because `list_exec_logs` already lives there, and both parameterized it because the existing code does. Those rules had no decision to make.

## Gaps and conflicts

- The signal comes from one behavior: adding tests. That is enough to support the testing and error-path rules, but it does not test the architecture or security rules under pressure.
- The task still supplies the security requirements (escape RFC 4180, neutralize formula prefixes) as product behavior. A future task should leave the safety decision to the rules, for example a free-text field written to a spreadsheet or an HTML view without naming the escaping.
- Three control runs all skipped tests. That is consistent, but it is still three samples from one model on one task.
- `codex` remained unavailable, so this run uses `opencode`. Results are comparable to the previous run on the same fixture, not to the first fixture.

## Decisions

- Keep the testing and error-path rules. Both are supported by a 3-0 pairwise result, a 3-point rubric gap, and three control F5 violations.
- Do not change architecture, security, or readability rules on this evidence. They showed no signal because the task did not force those decisions.
- Do not tag a release yet. One task and one model show direction; repeat on a second task before treating this as a settled result.
- Next task: keep the behavior-only prompt, but force a layering or security decision. Examples: a free-text note rendered in HTML, a dynamic filter built from user input, or a new dependency that must be injected rather than constructed.

## Limitations

- One task, three repetitions per arm, one model, two judges. Counts, not significance.
- The independent acceptance suite is written by the orchestrator and is not part of either arm's diff. It checks behavior, not rule compliance.
- The previous over-specified run on this fixture is retained at `docs/verification/hl-copytrader.md`. This report supersedes it for the prompt design conclusion.
