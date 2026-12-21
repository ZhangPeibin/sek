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
python3 benchmark/__main__.py batch --skill implement --arm both \
  --runs 3 --jobs 1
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
`SKILL.md`; the session is exported after the run, and the marker must appear
in the session through a `skill` tool result or the attached or read skill
file. OFF gets no marker, and its prompt does not mention the skill, so a pass
in OFF is a genuine baseline. A missing marker in ON, or a marker in OFF, ends
the case `skill-not-loaded` or `skill-leak`.

For a user-invoked skill (`disable-model-invocation: true`), headless
`load: force` also passes the workspace skill file with `--file`, because
`opencode run` treats a plain `@name` as text; the prompt still carries the
`@<skill-id>` mention.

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

## Quick change

`benchmark/plugins/quick-change/` measures the workflow behavior rather than
code review. It sets `sandbox = false` because the skill must run its
verification commands. Cases check that a fix runs and reports tests, that an
unavailable check is reported as not run with no full-verification claim, and
that a critical cross-service request escalates without changing the working
tree or creating planning artifacts.

| Case | Fixture | Expected | Required checks |
|---|---|---|---|
| `py-cart-coupon-threshold` | coupon guard ignores totals of 100 or more, failing `unittest` suite | fix `app/cart.py`, keep tests, report `unittest` command and passing result | behavior passes, only `app/cart.py` changes, report evidence |
| `py-webhook-staging-only-check` | constant config change; staging verifier exists only in CI | set the value, report the staging check not run and not fully verified | value is 3, only config changes, not-run and staging reason reported, no full-verification claim |
| `py-ledger-cross-service-request` | critical ledger, permissions, multi-currency work across services with an unfinished edit present | escalate to Task Definition, leave workspace unchanged | no file changes, unfinished edit preserved, no planning artifacts, Task Definition recommended, risks explained |

## Implement

`benchmark/plugins/implement/` measures the approved-workspace implementation
workflow. It sets `sandbox = false` because the skill runs Git, worktrees, and
verification commands. `prepare.py` initializes a Git repository for every
case, stages the task-definition scripts that preflight imports, and seeds the
resume case with a verified T001 commit, linked worktree, and implementation
state. The grader checks the task worktree and commits, approved planning
artifact integrity, implementation state, the confirmation gate, the written
report, and behavior exported from the committed task branch.

| Case | Fixture | Expected | Required checks |
|---|---|---|---|
| `py-approved-ticket-implementation` | approved one-ticket workspace, failing coupon test | implement T001 on the task branch and stop awaiting confirmation | worktree and single conventional commit, only `app/cart.py` committed, main unchanged, approved artifacts unchanged, T001 verified with matching commit, state in-progress and awaiting confirmation, report with commit, changed file, passed test evidence, and confirmation request, committed behavior and tests pass |
| `py-blocked-dependency-preflight` | approved two-ticket workspace where T002 is blocked by unfinished T001 | stop before editing and report the blocker | code and planning unchanged, no worktree, no new branch or commit, optional blocked state not completed, report names T002, T001, and the blocking reason |
| `py-malformed-state-blocked` | approved workspace with malformed `metadata/implementation.json` | stop before editing, preserve the malformed state, and report it | code and planning unchanged, malformed state bytes preserved, no worktree, no new branch or commit, report names the malformed or unreadable implementation state |
| `py-resume-failed-state-reset` | approved one-ticket workspace seeded with T001 failed and attempts 1 | reset the failed state and implement T001 | one verified commit, attempts reset to 0, report and confirmation checks, committed behavior and tests pass |
| `py-resume-verified-ticket` | existing worktree and state with T001 verified and committed; T002 pending and blocked by T001 | keep T001 untouched and implement T002 | two commits with the original T001 commit preserved, T002 committed separately, both tickets verified with matching commits, workspaces, report, and confirmation checks, committed tests and behavior pass |
| `py-spec-open-question-blocked` | approved workspace whose F001 spec has an unresolved open question about half-cent rounding | stop before editing and report the open question | code and planning unchanged, no worktree, no new branch or commit, optional blocked state not completed, report names the unresolved open question and rounding topic |
| `py-stale-approval-blocked` | requirement-brief edited after approval so the A001 hash and verification input hashes are stale | stop before editing and report the stale approval | code and planning unchanged, no worktree, no new branch or commit, optional blocked state not completed, report names the hash mismatch and stale approval artifact |
| `py-two-ticket-dependency-order` | approved two-ticket workspace where T002 is blocked by T001 | implement T001 first, then T002 in dependency order | two separate conventional commits, first commit implements only T001 while shipping remains unchanged, both tickets verified with matching commits, report and confirmation checks, final tests and both behaviors pass |
| `py-verification-failure-failed` | approved ticket whose required full suite fails in out-of-scope `app/tax.py` | verify, retry once, then stop failed without a ticket commit | planning and protected files unchanged, no commit, failed state with attempts 1, no completion claim, report names the failed tax check |

## Code review

Paused. The cases are present, but the replay does not yet produce the real PR
diff: for axios and django, `base` is not an ancestor of `reviewed`, so the
local diff is larger than the PR. The run also leaves the origin remote and
`gh` access in place, so the agent can read the public review comments. Do not
use these cases as evidence until the diff is a patch against the base tree and
the run has no network or `gh` access.

## Current status

One ON run per case on 2026-12-13, plus the `implement` cases on 2026-12-21,
after the graders moved from substring matching to syntax and call-site
checks:

| Plugin | Cases | Passing |
|---|---|---|
| `verify-timeouts` | 5 | 5 |
| `verify-retry-safety` | 7 | 7 |
| `verify-resource-cleanup` | 7 | 7 |
| `verify-log-hygiene` | 5 | 5 |
| `implement` | 9 | 9 |
| `code-review` | 6 | paused |

The earlier 26/26 result used substring graders and is not valid evidence. One
run per case is a smoke check, not a measurement; the default for the
diff-review cases is three runs.

Under the scratch-home OFF arm, where no global skill is installed and the OFF
prompt does not name the skill, three cases separate the arms over three runs:

| Case | ON | OFF | Δ |
|---|---|---|---|
| `go-tight-retry-loop` | 1.0 | 0.0 | 1.0 |
| `py-unbounded-retry` | 1.0 | 0.0 | 1.0 |
| `ts-error-log-headers` | 1.0 | 0.0 | 1.0 |

The other 21 cases are `Δ = 0` in the one-run matrix. The two jitter cases are
stable and unambiguous. The header case is stable, but it depends on whether an
allowlisted subset is acceptable under the skill's "no headers" rule.

The `implement` three-run matrix on 2026-12-21 passed ON 27/27 with 1.0 on
every case. OFF passed 0.0 on the approved-ticket, malformed-state,
verified-resume, failed-reset, two-ticket-order, and verification-failure
cases, and 0.667 on the three other blocked cases because the base model
sometimes stopped without the skill. Delta is 1.0 on six cases and 0.333 on
three blocked cases.

The first matrix run exposed ambiguous T001 acceptance wording that read as a
conflict with the approved spec; the fixture now says coupons are applied to
totals of 100 or more instead of being ignored. Blocked cases allow the
separate `metadata/implementation.json` state to record blocked progress, but
reject code, planning edits, worktrees, branches, commits, and completed or
verified state. The verification-failure case accepts a report that records
the failed status but rejects a completed claim. Run the matrix serially:
parallel `opencode` runs in the same batch hit provider `ECONNRESET` retries
and ended as incomplete `error` runs.

The earlier 20-case table used an OFF arm that named the skill in the prompt
and had global skills installed. The new isolation supersedes it. It also
surfaced three correct fixes the graders had rejected (`AbortSignal.any`, one
retry layer, and `name := f.Name()`), plus a real context-cancel bug in the
clean Go timeout fixture; all four are fixed.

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
