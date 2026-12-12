# Skill benchmark

Measures whether a skill produces the right result on a fixed case, using the
skill in this working tree. A plugin supplies the cases, the policy, and the
grader. The shared kit supplies the agent session, the workspace, and the
report.

## Run

```sh
python3 benchmark/__main__.py list
python3 benchmark/__main__.py run --skill verify-timeouts \
  --case py-missing-http-timeout
python3 benchmark/__main__.py batch --skill verify-timeouts --jobs 2
python3 benchmark/__main__.py smoke --skill verify-timeouts
```

Reports land in `benchmark/reports/`, which is gitignored.

Exit codes: `0` every required check passed, `1` a required check failed, `2` a
usage or plugin error, `3` the case did not finish (`budget`, `turns`,
`not-ready`, `prepare`).

## Layout

```text
benchmark/
├── kit/                 shared session, runner, plugin loader, grading
├── plugins/<skill>/
│   ├── plugin.toml      skill, adapter, policy, grader
│   ├── bench.py         policy factory
│   ├── prepare.py       optional workspace setup
│   ├── cases/<case>/    case.json, prompt.md, fixture, answer-key.json
│   └── checks/grade.py  deterministic checks
└── task-definition/     the planning benchmark, kept separate
```

A plugin is discovered by its directory name, which must match `skills/<id>/`.
`plugin.toml` says how to build the policy and the grader:

```toml
id = "verify-timeouts"
skill = "verify-timeouts"
adapter = "headless"
policy = "bench:make_bench"
grader = "checks.grade:grade"
cases = "cases"
```

## Skill under test

`prepare` copies `skills/<id>/` into the case workspace at
`.opencode/skills/<id>/`. OpenCode gives a project skill precedence over the
global install, so an edited skill is measured without running
`sek skills reinstall`. The report records the skill content hash.

For the OFF arm, no copy is made and `opencode.json` denies the skill, so the
global copy cannot leak into the control run. OFF is not the default; add it
once ON is stable.

## Adapters

- `headless` runs `opencode run --auto` in the workspace. It is cheap and is
  used by the diff-review and code-review plugins.
- `tui` drives the real OpenCode TUI in tmux. It is for a skill that opens
  forms or waits for approvals.

A case can override the plugin adapter with `"adapter": "tui"` or
`"adapter": "headless"`.

## Cases

A case is a directory with `case.json`, `prompt.md`, an optional `fixture/`,
and an `answer-key.json`. The prompt describes the symptom and the goal, not
the skill's checklist.

```json
{
  "id": "py-missing-http-timeout",
  "prompt": "prompt.md",
  "fixture": "fixture",
  "adapter": "headless",
  "load": "force",
  "model": "opencode-go/deepseek-v4.1-flash#high",
  "max_turns": 30,
  "budget_seconds": 600,
  "runs": 3
}
```

- `load: force` prepends `@<skill-id>` to the prompt. `auto` uses the prompt as
  written and tests triggering.
- `runs` is how many times the case runs. The report shows `pass_rate` and each
  run separately.

## Answer key

Every reply ends with one line:

```text
FINDINGS: <number>
```

The count is how many issues the agent found. The grader reads it for clean
cases and for defect cases, then applies the per-case checks:

| Check | What it reads |
|---|---|
| `report_matches` / `report_not_matches` | the agent's final reply |
| `file_matches` / `file_not_matches` | a file in the finished workspace |
| `file_changed` / `file_unchanged` | a file compared with the fixture |
| `diff_touched` | any changed file matching a glob |
| `expect_clean` | no changed file and `FINDINGS: 0` |
| `any_of` | at least one group of checks passes |

Required checks decide pass/fail. Forbidden checks fail the run when they
match. The grader writes `grade.json` and `grade.md` under the run directory.

## Code review

The code-review cases replay a real GitHub PR at a pinned commit. `prepare.py`
creates a fresh repository, shallow-fetches only the base and reviewed commits,
and checks out the reviewed commit. The prompt marks the run as a historical
replay, so the skill does not stop because the PR is closed.

The answer key comes from the human review comments at that commit and is
curated: style nits are non-blocking, and a comment the author rebutted is a
false-positive trap. Public review comments are contamination, so the report
records `contamination: high`. A force-push that removes the pinned commit ends
the case `incomplete`.

## Current status

One ON run per case, on 2026-12-13:

| Plugin | Cases | Passing |
|---|---|---|
| `verify-timeouts` | 5 | 5 |
| `verify-retry-safety` | 5 | 5 |
| `verify-resource-cleanup` | 6 | 6 |
| `verify-log-hygiene` | 4 | 4 |
| `code-review` | 6 | 6 |

One run is a smoke check, not a measurement. The default for the diff-review
cases is three runs; the code-review cases stay at one because each run calls
four reviewer agents and the heaviest case takes about 23 minutes.

## Requirements

- `opencode` on `PATH`, with the configured model.
- `tmux` for the `tui` adapter.
- `git` and `gh` for the code-review cases.
- `python3` 3.11 or newer.

## Design

The rationale, the eval matrix, and the per-skill cases are in
[`docs/feature/v0.7/skill-benchmark/plan.md`](../docs/feature/v0.7/skill-benchmark/plan.md).
The evaluation methodology and source links are in
[`docs/skill-evaluation.md`](../docs/skill-evaluation.md).
