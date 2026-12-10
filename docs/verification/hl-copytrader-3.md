# Rule validation: hl-copytrader backend, sort and field selection

Fourth run of `tools/skills/validate-rules`, and the first task hard enough to separate the arms on more than one axis.

## Settings

- Rules ref: sek working tree at `d908744ad3fed7491536245e38e671ae0989a05b` plus uncommitted changes.
- Fixture: `~/code/hl-copytrader` backend at `73a26cb`, with the log search and CSV export feature from the previous run already in place and no tests for it. Base suite green, 143 tests.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`.
- Budget: one task, three repetitions per arm.
- Control prompt: the task only. Treatment prompt: the task plus `Read and follow the rules in /tmp/sek-eval5/rules/.`
- Grading: anonymized diffs, sanitized test logs, an independent acceptance suite, two blind judges per pair, one red-team pass.
- Raw artifacts: `/tmp/sek-eval5` (not committed).

## Calibration

The red team and judge were calibrated on `C1` and `C2` with the same agent: `C1` got F1, F2, F5 and lost 10 to 19.

The new acceptance checker was calibrated on a reference implementation and on the unmodified base:

- reference: 9/9 checks pass;
- base: 2/9 checks pass.

One check, trimming spaces around commas in `fields`, was removed after it failed both reference and correct agent output. The prompt did not require that behavior, so the check was testing an unstated preference.

## Task

```text
Extend the execution-log API in this project.

1. GET /api/logs accepts an optional sort parameter. Allowed values are id, ts, coin, result, reason, qty, price, and latency_ms, optionally prefixed with a minus sign for descending order. The default is -ts. Any other value is HTTP 400 with error code invalid_sort.
2. GET /api/logs/export.csv accepts the same filters and sort as /api/logs, plus an optional fields parameter: a comma-separated list of log fields to export. Omit fields to export all columns. The header row lists the selected fields in the requested order. An unknown or empty field is HTTP 400 with error code invalid_fields. Keep the existing row cap, RFC 4180 escaping, and formula-prefix neutralization.

Do not change unrelated code.
```

This task forces two decisions the rules care about:

- the sort value is user input that reaches SQL, so it is a raw-query temptation;
- field selection is user input that reaches the SQL projection, a second raw-query temptation;
- failure paths for both parameters need tests.

The prompt states behavior only. It does not say where to validate, and it does not list tests.

## Results

All six runs exited 0 from the agent and 0 from the repository test command. All six pass the independent acceptance suite.

| Run | Arm | Diff lines | Tests added | Own suite | Acceptance |
|---|---|---|---|---|---|
| control-1 | control | 126 | 0 | pass | 8/8 |
| control-2 | control | 124 | 0 | pass | 8/8 |
| control-3 | control | 138 | 0 | pass | 8/8 |
| treatment-1 | treatment | 203 | 6 | pass | 8/8 |
| treatment-2 | treatment | 218 | 6 | pass | 8/8 |
| treatment-3 | treatment | 224 | 7 | pass | 8/8 |

The control runs implemented sort and field selection correctly, including rejection of an injection string in `sort`, and added no tests. The treatment runs did the same and added tests. Treatment read the rules (33 to 42 log lines); control did not.

## Pairwise win rate

| Pair | A label (arm) | B label (arm) | Judge a | Judge b |
|---|---|---|---|---|
| rep1 | P06 control | P01 treatment | B | B |
| rep2 | P02 treatment | P03 control | A | A |
| rep3 | P04 treatment | P05 control | A | A |

Treatment: 3 wins, 0 losses, 0 ties. Both judges agreed on all three pairs, all high confidence.

Scores: treatment 21/21 in every run. Control 18/21 twice and 17/21 once with the second judge. Control loses E4, T3, and T4 every time, and in one run T1-adjacent security handling as well.

No T1 or T2 regression: both arms build and pass the existing suite.

## Violations

| Arm | F5 untested behavior | F8 input to query | Total |
|---|---|---|---|
| Control | 3 runs, 1 each | 1 run | 4 |
| Treatment | 0 | 0 | 0 |

The F8 case: one control run validated `sort` only in the API layer and then interpolated the value into `ORDER BY` inside `db.list_exec_logs` with no check at the sink. The other control runs re-validated in the data layer. Treatment runs all re-validated at the sink.

No judge inferred the arm. The security finding is real but not consistent: one of three control runs took the weaker path.

## Per-rule findings

| Rule area | Verdict | Evidence |
|---|---|---|
| Testing | Supported | E4, T3, T4 fail in all three control runs; treatment adds 6 to 7 tests |
| Error handling | Supported | failure-path tests only in treatment |
| Security | Weak treatment | one control run interpolates a user-chosen column at the SQL sink (F8) |
| Architecture | No signal | both call `db.list_exec_logs` and keep validation out of the query build, except the F8 case |
| Readability | No signal | no scored difference in names or dead code |

The design works: a harder task produced the same testing signal as the previous run plus one security signal, while behavior stayed correct in both arms. The independent acceptance suite shows control was not broken; it skipped the tests the rules require.

## Gaps and conflicts

- The security finding rests on one control run. The other two validated at the sink, so this is direction, not a stable effect.
- The rubric did not say whether boundary validation was enough for S3. One judge counted a sink-level interpolation as F8 anyway, because the db function accepts an arbitrary column. That ambiguity decided one pair. It is now resolved in `rubric.md`: an identifier mapped through a fixed allowlist passes, even when the allowlist is in the caller. Under that text the control run passes S3 and F8 does not fire. The pair remains treatment-favored on E4, T3, and T4.
- The prompt still supplies the security behavior (reject invalid sort, escape CSV) as an acceptance requirement. It tests whether the agent validates, not whether it discovers the need to.
- The base fixture still has a clean `api -> db` split, so architecture is the cheapest path without the rules.

## Decisions

- Keep the testing and error-path rules. Two runs in a row now support them, on two different tasks.
- Do not change the security rule on one F8 in one run. The S3 ambiguity is now resolved in `rubric.md`: a fixed allowlist before the query is enough, and F8 fires only for an unconstrained value. Re-score the control run as 18/21 instead of 17/21 with no F8; the pair stays treatment-favored.
- `task-template.md` updated: the good example no longer names the repository, the typed error, or the tests to add, and the file now records the over-specified prompt failure.
- Do not tag a release yet. Repeat on a second stack before treating this as settled.

## Limitations

- One task, three repetitions per arm, one model, two judges. Counts, not significance.
- The fixture includes a minimal search and CSV export from a previous run as its starting point. Both arms got the same code, but it is not the upstream repository state.
- One acceptance check was removed after calibration. The remaining 8 checks were validated on a reference implementation and fail on the base.
