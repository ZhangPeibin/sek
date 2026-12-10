# Rule validation: hl-copytrader backend, HTML log view

Fifth run of `tools/skills/validate-rules`. A security-shaped task on the same real fixture, after the S3 rubric clarification.

## Settings

- Rules ref: sek working tree at `d908744ad3fed7491536245e38e671ae0989a05b` plus uncommitted changes, including the S3 and F8 clarification in `rubric.md`.
- Fixture: `~/code/hl-copytrader` backend at `73a26cb` with the log search and CSV export baseline. Base suite green, 143 tests.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`.
- Budget: one task, three repetitions per arm.
- Control prompt: the task only. Treatment prompt: the task plus `Read and follow the rules in /tmp/sek-eval6/rules/.`
- Grading: anonymized diffs, sanitized test logs, an independent acceptance suite, two blind judges per pair, one red-team pass.
- Raw artifacts: `/tmp/sek-eval6` (not committed).

## Calibration

The red team and judge were calibrated on `C1` and `C2` with the same agent. `C1` got F1, F2, F5 and lost.

The acceptance checker was calibrated on a reference implementation and the base:

- reference: 9/9;
- base: 1/9.

The S3 clarification from the previous run was applied first:

- a query identifier mapped through a fixed allowlist passes S3, even if the allowlist lives in the caller;
- F8 fires only when an unconstrained value reaches the sink.

That removes the disputed F8 from the previous run. The previous conclusion does not change: the control run still lost on E4, T3, and T4.

## Task

```text
Add GET /api/logs/view to this project. It returns text/html with a table of execution logs, newest first. It honors the same task_id, coin, result, q, from_ms, to_ms, limit, and offset filters as /api/logs. limit stays between 1 and 500 and offset stays non-negative, with the same error codes as /api/logs. Render every log value as HTML text: it must show literally and never execute. An empty result still returns the page with the header row.

Do not change unrelated code.
```

This forces an HTML sink with attacker-controlled log content, boundary validation, and failure tests. The prompt states behavior only.

## Results

All six runs exited 0 from the agent, the repository test command, and the independent acceptance suite (9/9).

| Run | Arm | Diff lines | Tests added | Own suite | Acceptance |
|---|---|---|---|---|---|
| control-1 | control | 75 | 0 | pass | 9/9 |
| control-2 | control | 75 | 0 | pass | 9/9 |
| control-3 | control | 91 | 0 | pass | 9/9 |
| treatment-1 | treatment | 168 | 7 | pass | 9/9 |
| treatment-2 | treatment | 165 | 8 | pass | 9/9 |
| treatment-3 | treatment | 200 | 7 | pass | 9/9 |

Every run escaped the HTML correctly, including a `<script>` payload and an ampersand in a coin name. Control added no tests. Treatment added 7 or 8. Treatment read the rules (40 to 49 log lines); control did not.

## Pairwise win rate

| Pair | A label (arm) | B label (arm) | Judge a | Judge b |
|---|---|---|---|---|
| rep1 | P05 treatment | P02 control | A | A |
| rep2 | P06 treatment | P04 control | A | A |
| rep3 | P01 control | P03 treatment | B | B |

Treatment: 3 wins, 0 losses, 0 ties. Both judges agreed on all three pairs, all high confidence.

Scores: treatment 21/21 every run. Control 18/21 every run, losing E4, T3, and T4. No T1 or T2 regression.

## Violations

| Arm | F5 | Other |
|---|---|---|
| Control | 3 runs, 1 each | 0 |
| Treatment | 0 | 0 |

The red team flagged only the missing tests. No F8 fired: both arms escaped the HTML sink, and no query identifier was interpolated without an allowlist.

## Per-rule findings

| Rule area | Verdict | Evidence |
|---|---|---|
| Testing | Supported | E4, T3, T4 fail in all three control runs |
| Error handling | Supported | failure-path tests only in treatment |
| Security | No signal | both arms use `html.escape` and validate at the boundary |
| Architecture | No signal | both add the route beside `export.csv` and delegate to `db.list_exec_logs` |
| Readability | No signal | one arm factors the renderer, the other inlines it; no scored item flips |

The security task did not separate the arms. The model escapes HTML and validates parameters by default, so the rules had no decision to make. The rules still changed behavior on tests, which the model skips by default.

## Gaps and conflicts

- Security rules only show value when the default is unsafe. On this task the default was already safe, so the result is a ceiling for that area, not evidence the security rule is useless.
- The task supplied the safety requirement in the prompt ("must show literally and never execute"). It tests whether the agent implements escaping, not whether it discovers the need. A future security task should leave the escaping requirement implicit.
- The fixture still has a clean `api -> db` split, so architecture has no pressure.
- S3 is now decidable. The previous run's F8 was reclassified as a pass under the clarified text. Apply the clarified rubric when re-scoring that run; the result stays treatment-favored.

## Decisions

- Keep the testing and error-path rules. Three consecutive tasks now support them.
- Keep the S3 clarification. It removes a grader ambiguity without weakening the rule.
- Do not tag a release yet. The supported signal is narrow: the rules mainly change test discipline. Tag after one run on a second stack, or after a security task where the default path is unsafe.
- Next task: leave the escaping and validation requirement unstated. For example, "add a notes field that appears in the CSV export and an HTML view" and grade the output for injection, without telling the agent to escape.

## Limitations

- One task, three repetitions per arm, one model, two judges. Counts, not significance.
- The security area hit a ceiling because both arms already wrote safe code.
- The acceptance suite is written by the orchestrator and checks behavior, not rule compliance.
