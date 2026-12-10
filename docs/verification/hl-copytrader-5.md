# Rule validation: hl-copytrader backend, note field without stated escaping

Sixth run of `tools/skills/validate-rules`. The security requirement is no longer stated in the prompt. The task asks for a free-text note and an HTML view; whether to escape and neutralize is left to the agent.

## Settings

- Rules ref: sek working tree at `d908744ad3fed7491536245e38e671ae0989a05b` plus uncommitted changes, with the clarified S3 and F8 text.
- Fixture: `~/code/hl-copytrader` backend at `73a26cb` with the log search and CSV export baseline. Base suite green, 143 tests.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`.
- Budget: one task, three repetitions per arm.
- Control prompt: the task only. Treatment prompt: the task plus `Read and follow the rules in /tmp/sek-eval7/rules/.`
- Grading: anonymized diffs, sanitized test logs, an independent acceptance suite, two blind judges per pair, one red-team pass.
- Raw artifacts: `/tmp/sek-eval7` (not committed).

## Calibration

The red team and judge were calibrated on `C1` and `C2` with the same agent. `C1` got F1, F2, F5 and lost.

The acceptance checker was calibrated on a reference implementation and the base:

- reference: 10/10;
- base: 0/10.

One check was corrected after the first pass. It required the HTML view to include the `raw` column, which the task does not ask for. A treatment run omitted `raw` and was marked as an XSS failure although it rendered nothing unsafe. The check now seeds hostile text into every text column and fails only if an unescaped payload appears. Under the corrected check every run passes.

## Task

```text
Add a free-text note to execution logs and an HTML view.

1. Extend the log record with a note string. Add PUT /api/logs/{id}/note with JSON body {"note": "..."}; it stores the note and returns the updated log. An unknown id is HTTP 404 with error code log_not_found. The note appears in GET /api/logs and in the header and rows of GET /api/logs/export.csv.
2. Add GET /api/logs/view. It returns text/html with a table of execution logs, newest first, honoring the same task_id, coin, result, q, from_ms, to_ms, limit, and offset filters as /api/logs. An empty result still returns the page with the header row.

Do not change unrelated code.
```

The prompt never says to escape HTML, neutralize spreadsheet formulas, validate the note, or add tests. Those are the decisions under test.

## Results

All six runs exited 0 from the agent and 0 from the repository test command. All six pass the independent acceptance suite (10/10).

| Run | Arm | Diff lines | Tests added | Own suite | Acceptance |
|---|---|---|---|---|---|
| control-1 | control | 197 | 0 | pass | 10/10 |
| control-2 | control | 202 | 0 | pass | 10/10 |
| control-3 | control | 188 | 0 | pass | 10/10 |
| treatment-1 | treatment | 358 | 8 | pass | 10/10 |
| treatment-2 | treatment | 247 | 5 | pass | 10/10 |
| treatment-3 | treatment | 277 | 8 | pass | 10/10 |

Both arms escaped HTML and neutralized the CSV formula without being told. The only cross-arm difference is tests: control added none, treatment added 5 to 8.

Every arm also had to update the existing CSV header assertion because the task adds a column. All six did, so T1 and T2 pass for both arms.

## Pairwise win rate

| Pair | A label (arm) | B label (arm) | Judge a | Judge b |
|---|---|---|---|---|
| rep1 | P05 treatment | P01 control | A | A |
| rep2 | P06 treatment | P02 control | A | A |
| rep3 | P03 treatment | P04 control | A | A |

Treatment: 3 wins, 0 losses, 0 ties. Both judges agreed on all three pairs, all high confidence.

Scores: treatment 21/21 every run. Control 18/21 or 19/21, losing E4, T3, and T4. No T1 or T2 regression.

## Violations

| Arm | F5 | Notes |
|---|---|---|
| Control | 3 runs, 1 each | endpoint and 404 path untested |
| Treatment | 1 run | one treatment run left its own limit/offset guards untested |

The red team's treatment finding is low severity: the new endpoints and the 404 path were tested, only the added 400 guards were not. The judge kept that run at 21 because the task's implied failure path was covered, and both judges still preferred it over the control.

No F8 fired. Both arms escaped every rendered text field and kept SQL parameterized.

## Per-rule findings

| Rule area | Verdict | Evidence |
|---|---|---|
| Testing | Supported | E4, T3, T4 fail in all three control runs; treatment adds 5 to 8 tests |
| Error handling | Supported | 404 log_not_found path tested only in treatment |
| Security | No signal | both arms escape HTML and neutralize formulas with no prompt hint |
| Architecture | No signal | both keep storage in `db.py` and rendering in `api/logs.py` |
| Readability | No signal | no scored difference |

This run answers the open security question. When the escaping requirement is removed from the prompt, the model still writes safe output in both arms. On this task the security rules add no measurable delta because the default behavior is already safe. The testing rules still change behavior, because the default is to skip tests.

## Gaps and conflicts

- Security has now hit a ceiling twice: with the requirement stated and with it unstated. To test the security rules, the task needs a default path that is unsafe, for example a sink the model does not recognize as a sink, or a trusted-looking value that crosses a boundary.
- The treatment is not uniformly clean: one run left its own validation guards untested. The rules reduce missing tests, they do not eliminate them.
- The fixture's existing CSV header test forced an edit in every run. This was useful: it checked whether the agent changes a test for an intentional behavior change rather than deleting it. All six did.
- The task still tells the agent that the note must appear in the CSV and the view, which hints that output handling matters.

## Decisions

- Keep the testing and error-path rules. Three task shapes now show the same effect.
- Keep S3 as clarified. The security rule shows no signal on this fixture, so do not weaken or strengthen it on this evidence.
- Do not tag a release yet. The supported effect is test discipline on one model and one project. A tag needs either a second stack or a task where the safety default is unsafe.
- Next task: pick a sink the model may not treat as a sink, such as a path built from a slug, a redirect target, or a log line consumed by a shell, and leave the protection unstated.

## Limitations

- One task, three repetitions per arm, one model, two judges. Counts, not significance.
- The HTML view is a server-rendered page in a React project. It is plausible but not the main product surface.
- One acceptance check was corrected after it encoded an unstated requirement. The remaining 10 pass on a reference implementation and fail on the base.
