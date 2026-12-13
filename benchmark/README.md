# Skill benchmark

Measures whether a skill produces the right result on a fixed case, using the
skill in this working tree. A plugin supplies the cases, the policy, and the
grader. The shared kit supplies the agent session, the workspace, and the
report.

## Run

```sh
python3 benchmark/__main__.py list
python3 benchmark/__main__.py run --skill verify-timeouts \
  --case py-missing-http-timeout --arm both --runs 3
python3 benchmark/__main__.py batch --skill verify-timeouts --jobs 2 \
  --runs 3 --threshold 0.67
python3 benchmark/__main__.py smoke --skill verify-timeouts
```

Reports land in `benchmark/reports/`, which is gitignored. `--arm both` runs ON
and OFF and writes `delta` in `summary.json`. ON is the gate; OFF is diagnostic.
`--threshold` is the ON pass rate a case must reach, default `1.0`.

Exit codes: `0` every required check passed, `1` a required check failed, `2` a
usage or config error, `3` the case did not finish (`budget`, `prepare`,
`error`, `not-ready`).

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

Headless runs use a scratch `HOME`/`XDG` that contains only the provider auth
and config. The user's skill directories and global `AGENTS.md` are not copied,
so the workspace skill is the only source. ON appends a marker to the copied
`SKILL.md`; the session is exported after the run, and the marker must appear in
the `skill` tool output. OFF gets no marker, and its prompt does not mention the
skill, so a pass in OFF is a genuine baseline. A missing marker in ON, or a
marker in OFF, ends the case `skill-not-loaded` or `skill-leak`.

For the OFF arm, no copy is made and `opencode.json` denies the skill, so the
global copy cannot leak into the control run.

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

## Grading

Every reply ends with `FINDINGS: <number>`, the count of blocking issues found.

Each verify plugin ships `checks/grade.py`. It reads the finished workspace and
the reply, and checks the call site or the syntax: an AST for Python, an
argument scan for Go and TypeScript, and a file diff for the clean cases. A
comment, a report sentence, or a wrong fix must not pass. A correct fix with a
different shape should.

A clean case requires no changed file and `FINDINGS: 0`. A defect case requires
`FINDINGS: 1` or more, the reported location, and the behavior or call-site
check for that case. `answer-key.json` remains a human-readable record of the
case; the grader is the source of truth.

`summary.json` records `arms` (`on` and `off` when requested), `delta`, `model`,
`runs`, and each run. `grade.json` records the arm, model, return code, skill
hash, and source metadata.

## Code review

Paused. The cases are present, but the replay does not yet produce the real PR
diff: for axios and django, `base` is not an ancestor of `reviewed`, so the
local diff is larger than the PR. The run also leaves the origin remote and
`gh` access in place, so the agent can read the public review comments. Do not
use these cases as evidence until the diff is a patch against the base tree and
the run has no network or `gh` access.

## Current status

One ON run per case on 2026-12-13, after the graders moved from substring
matching to syntax and call-site checks:

| Plugin | Cases | Passing |
|---|---|---|
| `verify-timeouts` | 5 | 5 |
| `verify-retry-safety` | 7 | 7 |
| `verify-resource-cleanup` | 7 | 7 |
| `verify-log-hygiene` | 5 | 5 |
| `code-review` | 6 | paused |

The earlier 26/26 result used substring graders and is not valid evidence. One
run per case is a smoke check, not a measurement; the default for the
diff-review cases is three runs.

The full one-run ON/OFF gives `Δ = 1` on 3 of 20 cases and `Δ = 0` on 17. A
three-run check on those three:

| Case | ON | OFF | Δ |
|---|---|---|---|
| `go-tight-retry-loop` | 1.0 | 0.333 | 0.667 |
| `py-unbounded-retry` | 1.0 | 1.0 | 0.0 |
| `ts-error-log-headers` | 1.0 | 0.667 | 0.333 |

The Python delta was noise. The Go jitter case is the only stable, unambiguous
effect. The header case is small and depends on whether an allowlisted subset
is acceptable.

Four harder cases added after that run, `py-idempotency-key-reuse`,
`py-nested-retry`, `py-generator-cursor`, and `py-multi-error-log`, each passed
ON and OFF in one run. They did not separate the arms either.

Use the suite as a regression gate: ON must keep passing, and the OFF arm shows
where the skill still adds something.

## Requirements

- `opencode` on `PATH`, with the configured model.
- `tmux` for the `tui` adapter.
- `git` and `gh` for the paused code-review cases.
- `python3` 3.11 or newer.

## Design

The rationale, the eval matrix, and the per-skill cases are in
[`docs/feature/v0.7/skill-benchmark/plan.md`](../docs/feature/v0.7/skill-benchmark/plan.md).
The evaluation methodology and source links are in
[`docs/skill-evaluation.md`](../docs/skill-evaluation.md).
