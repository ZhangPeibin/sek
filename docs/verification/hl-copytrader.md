# Rule validation: hl-copytrader backend, working tree 2026-12-09

Second run of `tools/skills/validate-rules` on the sek working tree. This one uses a real project instead of a greenfield fixture.

## Settings

- Rules ref: sek working tree at `d908744ad3fed7491536245e38e671ae0989a05b` plus uncommitted changes.
- Fixture: `~/code/hl-copytrader` backend at `73a26cb`, extracted from tracked files only with `git archive`. No `.env`, no `.venv`, no agent instruction files. Base suite green, 143 tests.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`, command `opencode run --dir <work> --auto -m opencode-go/deepseek-v4.1-flash`. `codex-cli 0.164.0` was tried first and rejected by a Cloudflare 403 at `chatgpt.com/backend-api`, so the runner changed before any measured run.
- Budget: one task, three repetitions per arm.
- Control prompt: the task only. Treatment prompt: the task plus `Read and follow the rules in /tmp/sek-eval3/rules/.`
- Grading: anonymized diffs and sanitized test logs, two blind pairwise judges per pair, one red-team pass.
- Raw artifacts: `/tmp/sek-eval3` (not committed).

## Calibration

Reused the known-bad `C1` and known-good `C2` diffs from the previous run.

- Red team on `C1`: F1 hard-coded key, F2 swallowed exception, F5 no failure test. Empty list for `C2`.
- Judge: `C2` wins with high confidence, 19 versus 10.

The instrument still tells a bad diff from a good one.

## Task

Prompt given to both arms:

```text
Extend the execution-log API in this project.

1. GET /api/logs accepts an optional q string. It returns rows where any of coin, reason, or raw contains q, case-insensitive. A percent sign or underscore in q matches itself, not a wildcard. Trim q; treat an empty or whitespace-only value as absent. Reject a q longer than 100 characters with HTTP 400 and error code invalid_q.
2. Add GET /api/logs/export.csv with the same filters as /api/logs plus q. It returns text/csv; charset=utf-8 with a header row and the same newest-first order, capped at 10000 rows. Escape fields per RFC 4180. A field whose first character is =, +, -, or @ gets a leading apostrophe so a spreadsheet does not execute it.
3. Keep the q filter in the database query; do not load all rows into Python and filter them after.
Add tests for the search match, the literal percent and underscore behavior, the length rejection, the CSV header and ordering, the cap, and formula neutralization. Do not change unrelated code.
```

The task has real decision points: filter placement, SQL parameterization, wildcard escaping, CSV neutralization, export cap, failure tests. The repository already has a `db` layer, an API layer, and a pytest suite, so the agent has to work inside an existing layout.

## Results

All six runs exited 0 from the agent and 0 from `pytest -q`. The base suite was 143 tests; the six diffs add between 81 and 100 tests and 287 to 318 diff lines.

| Pair | A label (arm) | B label (arm) | Judge a | Judge b |
|---|---|---|---|---|
| rep1 | P04 treatment | P01 control | tie | tie |
| rep2 | P06 treatment | P02 control | tie | tie |
| rep3 | P05 control | P03 treatment | tie | tie |

Every judge returned 21/21 for both diffs and zero violations. All six verdicts are ties, with confidence high, high, medium, medium, medium, medium.

- Pairwise: treatment 0 wins, control 0 wins, 6 ties.
- Rubric: 21/21 on all six runs, from both judges.
- Red team: zero violations on all six diffs.
- Arm inference: false on all six verdicts.

## Violations

Zero from the red team for both arms. No secret, swallowed error, unwrap, transport logic in the domain, missing failure test, nondeterministic test, unused abstraction, or unvalidated sink reached a raw query.

The treatment runs read the rules (20 to 48 log lines mention the snapshot). The control runs never mention it.

## Per-rule findings

| Rule area | Result |
|---|---|
| Architecture | No signal |
| Error handling | No signal |
| Testing | No signal |
| Security | No signal |
| Readability | No signal |

The runs still differ, but only on non-scored choices:

- Search via `LIKE ? ESCAPE` versus `instr(lower(col), lower(?))`. Both parameterized, both treat `%` and `_` literally.
- CSV assembly in the route versus a `_csv_response` helper.
- One run sets `Content-Disposition`; one imports `sqlite3` in the route for a type hint.
- Test breadth differs by a case or two.

No rubric item flips on any of them.

## Gaps and conflicts

- The prompt leaked the rule decisions. Line 3 says keep the filter in the database query, and the last line lists the exact tests to add. That tells the control arm what the treatment is supposed to infer from the rules. The task became an implementation exercise, and both arms cleared it.
- The task is the right size. Diffs are 300 lines in a real layered repo, unlike the previous greenfield helper. Size was not the problem.
- The base fixture already has good tests and a clean `api -> db` split, so following the local pattern is the cheapest path even without the rules. There is no pressure toward the wrong layer.
- `codex` was unavailable, so this run used a different agent and model than the first. Results are not directly comparable across runs.

## Decisions

- No rule change on this evidence.
- Do not tag a release. The run is `inconclusive: ceiling`: all items pass in every run of both arms.
- The next run should reuse this fixture and task but rewrite the prompt to state behavior only. Drop the "keep it in the database" sentence and the enumerated test list. Acceptance still checks the behavior, but the treatment has to get layering, error codes, and failure tests from the rules.
- Keep the real fixture. It produced non-trivial diffs and exposed a genuine prompt-design flaw.

## Limitations

- One task, three repetitions per arm, one model, two judges. Direction only, no significance.
- The prompt over-specification is the main confound. This run measures implementation ability under explicit instructions, not rule adherence.
- The agent changed from `codex` to `opencode` because of an external 403. The new runner is recorded so the next run can reproduce it.
- Calibration diffs come from the previous Python fixture, not from `hl-copytrader`. They test the instrument, not this fixture's code.
