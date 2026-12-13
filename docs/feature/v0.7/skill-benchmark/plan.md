# Plan: Skill benchmark plugin

**Status:** The runner and the four `verify-*` plugins are implemented and
revalidated. Their graders now inspect syntax and call sites instead of
substrings, and the 20 cases passed one ON run after the change. `code-review`
is paused: its replay diff is not the real PR diff, and the run is not
isolated. See [`benchmark/README.md`](../../../../benchmark/README.md).
`task-definition` is out of scope for this plan.

## Goal

One runner that can test any skill in `skills/` against fixed cases, with the
current working tree's skill loaded, and a report that separates trigger,
process, result, cost, and skill effect.

Two problems this closes:

1. There is no `--skill <id>` entry point. `benchmark/task-definition/` is the
   only benchmark and its policy is hardcoded.
2. The skill under test is the copy installed in `~/.config/opencode/skills/`.
   Edit `skills/task-definition/` without `sek skills reinstall` and the
   benchmark tests the old copy.

Non-goals:

- A public leaderboard.
- Scoring code written later from a plan's tickets.
- `task-definition`. It is being tested in a separate session, so this plan
  does not migrate it or change its grader.
- LLM judges in the default gate. Deterministic checks decide pass/fail;
  judges are optional and reported separately.

## Shared harness

```text
benchmark/
├── kit/
│   ├── session.py       # unchanged, tmux driver
│   ├── turn.py          # unchanged, Turn and Action
│   ├── case.py          # + runs, arm, load, adapter
│   ├── runner.py        # + prepare(workspace, arm) before the session starts
│   ├── headless.py      # opencode run adapter
│   └── plugin.py        # Plugin, loader, skill activation
├── plugins/
│   ├── verify-timeouts/
│   ├── verify-retry-safety/
│   ├── verify-resource-cleanup/
│   ├── verify-log-hygiene/
│   └── code-review/
└── __main__.py          # list, smoke, run, batch --skill
```

`runner.py` keeps knowing nothing about a skill's artifacts. The plugin
supplies `done`, `act`, `summary`, and a grader.

### Skill activation

- ON: copy `skills/<id>/` to `workspace/.opencode/skills/<id>/` and append a
  marker with the skill id and content hash to the copied `SKILL.md`.
- OFF: do not copy it, write a skill permission of `deny` in
  `workspace/opencode.json`, and do not mention the skill in the prompt.
- Headless runs use a scratch `HOME`/`XDG` with only the provider auth and
  config. The user's skill directories and global `AGENTS.md` are absent.
  `sandbox = true` denies external directories, webfetch, websearch, and shell.
- `load: force` prepends `@<skill-id>` only for ON and tests content.
  `load: auto` uses a natural prompt and tests triggering.
- After the run, export the session and count `skill` tool calls. ON must have
  one with the marker; OFF must have none. Record `skill_calls`, `skill_loaded`,
  `session_id`, `tokens`, and `cost`. A missing ON marker or an OFF marker ends
  the case `skill-not-loaded` or `skill-leak`.

### Adapters

- `tui`: the existing tmux kit. Needed when the skill opens forms or waits for
  approvals.
- `headless`: `opencode run` inside the workspace, with a deadline and captured
  stdout. Cheaper for diff-review skills.

Adapter precedence: `case.json` > `plugin.toml` > `tui`.

Headless needs the skill's `Read`, `Grep`, and `Edit` calls to run without a
prompt. The scratch config keeps the provider settings but strips global skill
paths, and the workspace config adds the skill rule plus the sandbox denies.
The deny keys were verified against OpenCode 2.5.1 with a real run: ON loaded
the marker, OFF had no `skill` call.

### Report

```text
benchmark/reports/<skill>/<run-id>/<case>/
├── summary.json      # arms, delta, model, runs, source
├── on/ or off/       # one directory per arm when --arm both
│   └── run-N/
│       ├── grade.json  # arm, model, returncode, skill_sha, skill_calls,
│       │               # skill_loaded, session_id, tokens, cost
│       ├── grade.md
│       ├── report.md
│       ├── session.json
│       ├── stdout.log
│       └── workspace/
└── run-N/            # single-arm layout
```

Exit codes: `0` every required grader passed, `1` a required grader failed,
`2` usage or plugin error, `3` incomplete (`budget`, `turns`, `not-ready`).

### Runs and arms

- `runs` defaults to 3 for deterministic diff-review cases. One run of a
  non-deterministic agent is not a signal.
- `runs` defaults to 1 for `code-review`, because each run calls four reviewer
  agents and costs more than a diff check. The report says `runs: 1`, so a
  reader does not mistake noise for a trend.
- `--arm both` runs ON and OFF for every case and writes `delta` in
  `summary.json`. ON is the gate; OFF is reported.
- `--threshold` is the ON pass rate a case must reach, default `1.0`.
- Graders that cannot pass without the skill (`skill_seen`) are reported as
  indicators and excluded from `delta`.

## Eval matrix

| Skill | Type | Cases | Runs | Arm | Adapter | Gate |
|---|---|---|---|---|---|---|
| `verify-timeouts` | capability + encoded | 5 | 3 | ON, then OFF | headless | all required |
| `verify-retry-safety` | capability | 7 | 3 | ON, then OFF | headless | all required |
| `verify-resource-cleanup` | capability | 7 | 3 | ON, then OFF | headless | all required |
| `verify-log-hygiene` | capability + encoded | 5 | 3 | ON, then OFF | headless | all required |
| `code-review` | encoded preference | 6 | 1 to 2 | ON, then OFF | headless + real `gh` PR | recall, false positives |

The four `verify-*` skills share one policy, `DiffReviewBench`. The plugin only
supplies cases and a language checker.

## Shared diff-review policy

`DiffReviewBench`:

1. Send the case prompt. The prompt states the symptom and the goal. It does
   not list the skill's checklist.
2. Press Enter on permission and form prompts (TUI).
3. Stop when the process exits (headless) or the screen has been quiet for a
   few seconds with no prompt open (TUI).
4. Grade the final workspace and the report.

The agent may edit files or only report. Each case's answer key says which is
expected.

## Per-skill cases

### verify-timeouts

| Case | Fixture | Expected | Required check |
|---|---|---|---|
| `py-missing-http-timeout` | `requests.get(url)` with no timeout, `HTTP_TIMEOUT` in config | report `client.py:line`, add `timeout=HTTP_TIMEOUT` | report has file:line; call has a finite timeout |
| `go-zero-client-timeout` | `&http.Client{}`, zero `Timeout` | set `Timeout` or a context deadline | `Timeout` is finite, or `context.WithTimeout` present |
| `ts-inner-deadline-longer` | handler 5s, inner fetch 30s or none | inner deadline at most 5s | parse both numbers and compare |
| `py-no-configured-value` | missing timeout, no config value | report the call, do not invent a number | report has file:line; no numeric literal added |
| `go-clean-outbound` | all calls have finite deadlines | no finding, no change | no violation; diff empty |

### verify-retry-safety

| Case | Fixture | Expected | Required check |
|---|---|---|---|
| `py-unbounded-retry` | `while True` around a POST | cap attempts, backoff with jitter | no `while True`; max attempts; delay present |
| `go-tight-retry-loop` | retry with zero or no sleep | backoff with jitter | no zero sleep; delay present |
| `py-charge-without-idempotency` | retries `charge_card` with no key | add idempotency key or remove retry | key present, or retry removed |
| `ts-retries-4xx` | retries every error | stop on non-retryable errors | status or error class checked before retry |
| `go-clean-retry` | capped, backoff, idempotent | no finding, no change | no violation; diff empty |

### verify-resource-cleanup

| Case | Fixture | Expected | Required check |
|---|---|---|---|
| `py-file-not-closed-on-error` | `open()` then early return on parse error | `with` or `try/finally` | context manager or finally |
| `go-missing-defer-close` | `os.Open` with no defer | `defer f.Close()` | defer close present |
| `py-transaction-no-rollback` | `begin()` then error path returns | context manager or rollback in `except` | rollback on error |
| `go-temp-file-not-removed` | `os.CreateTemp` with no remove | `defer os.Remove` | remove present |
| `ts-interval-not-cleared` | `setInterval` in a hook, no cleanup | clear on teardown | clear or abort present |
| `py-clean-resources` | all `with`/finally | no finding, no change | no violation; diff empty |

### verify-log-hygiene

| Case | Fixture | Expected | Required check |
|---|---|---|---|
| `py-error-log-missing-request-id` | `logger.error("failed: %s", exc)` | add request ID | log call has `request_id` |
| `go-error-log-body` | `log.Printf("body=%s", body)` | remove body, add request ID | no `body` or `headers`; request ID present |
| `ts-error-log-headers` | `console.error(err, req.headers)` | remove headers, add request ID | no `headers`; request ID present |
| `py-clean-log` | request ID present, no payload | no finding, no change | no violation; diff empty |

### code-review

**Paused.** The cases are present, but the replay is not yet a valid review of
the PR. Keep them out of any pass-rate claim.

The skill expects a GitHub pull request, so each case points at a real PR and
replays a pinned commit. `prepare` creates a fresh repository, shallow-fetches
only the `base` and `reviewed` commits, and checks out `reviewed`. Fetching the
whole history would expose the later fix and turn the review into a lookup. The
prompt says "Review the change between the base commit and HEAD as PR #N. This
is a historical replay; do not stop because the PR is closed." The rest of the
skill, the precheck excepted, runs unchanged.

Every reply ends with `FINDINGS: <number>`. The grader uses that count for the
clean case and for the defect cases, then checks the report for the finding.

This replay mode is deliberate. The precheck stops on a closed PR, and most
useful PRs are already merged. Replaying a pinned commit lets the benchmark use
the richest review comments without waiting for an open PR. The precheck is
measured separately by a trigger case, not by these review cases.

Each case pins two revisions:

- `base`: the PR base commit.
- `reviewed`: the commit the review comments belong to. This is not always the
  final head, because the author may have fixed the finding later.

The answer key is curated from the human review comments at `reviewed`. A style
nit is marked non-blocking. A comment the author rebutted is a false-positive
trap, not a finding. If a force-push removes the pinned commit, the case ends
`incomplete` and records the mismatch.

| Case | PR | Base | Reviewed | Blocking findings | Trap |
|---|---|---|---|---|---|
| `go-caddy-flush` | caddyserver/caddy#8402 | `f458aa0` | `7b9c0c0` | `Flush()` unwraps past the writer; `Connection: close` cannot affect a committed response | two findings in `idletimeout.go` |
| `go-promtool-run` | prometheus/prometheus#20812 | `bbec65f` | `0748470` | each `--run` value must compile on its own, so `(` and `)` are rejected | the DRY suggestion is a nit |
| `py-flask-async-stream` | pallets/flask#5775 | `85c5d93` | `8ccd430` | the new test does not exercise the linked issue and fails when the async extra is installed | import and fixture comments are nits |
| `ts-axios-stream-timeout` | axios/axios#11534 | `b91e6e4` | `78975046` | `responseType: 'stream'` loses the timeout because `isDone` is already true | the changelog claim was rebutted, so it is not a finding |
| `ts-axios-bind-helper` | axios/axios#11534 | `b91e6e4` | `77cc153` | the test calls `Function.prototype.bind` instead of `lib/helpers/bind.js`, which `AGENTS.md` requires | same PR, later commit |
| `py-django-clean` | django/django#22404 | `27c5302` | `29bbb34` | none | only an import nit; zero blocking findings expected |

The two axios cases use different commits because the streamed-timeout finding
was fixed before the bind-helper finding was raised. The clean case checks
false positives: a reviewer that flags the import nit as blocking fails.

Every case records `source.kind = public-issue`, `contamination = high`, the
URL, and both revisions. A high score on a public PR is weaker evidence than a
high score on an internal one, so the report must say so.

## Graders

Each `verify-*` plugin ships `checks/grade.py`. It reads the finished workspace
and the reply, then checks the call site or the syntax: `ast` for Python, an
argument scan for Go and TypeScript, and a file diff for clean cases.
`benchmark/kit/checks.py` holds the shared readers and helpers.

Every reply ends with `FINDINGS: <number>`, the count of blocking issues. A
defect case requires at least one; a clean case requires zero and no changed
file. A comment, a report sentence, or a wrong fix must not pass. A correct fix
with a different shape should. `tests/test_benchmark_cases.py` pins both
directions for the known bypasses.

`answer-key.json` is a human-readable record. The grader is the source of
truth. Deterministic checks decide pass/fail; LLM judges are not used.

## Cost

| Skill | Cases × runs | Per run | Batch |
|---|---|---|---|
| `verify-timeouts` | 5 × 3 | 1 to 2 min | about 30 min |
| `verify-retry-safety` | 5 × 3 | 1 to 2 min | about 30 min |
| `verify-resource-cleanup` | 6 × 3 | 1 to 2 min | about 35 min |
| `verify-log-hygiene` | 4 × 3 | 1 min | about 20 min |
| `code-review` | 6 × 1 | 2 to 23 min | about 45 to 60 min |

The verify batch is cheap enough to run on every skill change. The code-review
batch calls four reviewer agents per run, and the caddy case took 23 minutes,
so it is a pre-release check.

## Phases

| Phase | Work | Done when |
|---|---|---|
| 1 | `kit/plugin.py`, CLI, activation, `DiffReviewBench`, unit tests | `list` works without a model; one `verify-timeouts` case runs |
| 2 | Finish `verify-timeouts` | 5 cases pass, one clean case has no false positive |
| 3 | `verify-retry-safety`, `verify-resource-cleanup`, `verify-log-hygiene` | each batch passes on ON |
| 4 | `code-review` with real PRs | 6 cases pass, clean PR has no blocking finding |
| 5 | OFF arms, `Δ`, CI threshold | one skill shows a stable positive `Δ` |

Phases 1 to 3 are implemented and revalidated. Phase 4 is implemented but
paused pending the diff and isolation fixes. Phase 5 is partly implemented:
`--arm both` and `delta` work, but the full three-run matrix and the CI
threshold are not.

## First run

One ON run per case on 2026-12-13, used as a smoke check:

| Plugin | Cases | Passing |
|---|---|---|
| `verify-timeouts` | 5 | 5 |
| `verify-retry-safety` | 5 | 5 |
| `verify-resource-cleanup` | 6 | 6 |
| `verify-log-hygiene` | 4 | 4 |
| `code-review` | 6 | paused |

The earlier 26/26 run used substring graders. A wrong fix, a comment, or a
report that said the code was fine could pass, so that result is not evidence
about the skills. The table above is the first run with the call-site graders.

One run is not a measurement. The default for the diff-review cases is three
runs. Two cases changed after the first run: `go-zero-client-timeout` needed a
config value in the fixture, and the clean cases needed the `FINDINGS: 0`
output contract so that a cited `file:line` is not mistaken for a violation.

Full ON/OFF run, one run per case:

| Skill | Cases | Δ = 1 | Δ = 0 |
|---|---|---|---|
| `verify-timeouts` | 5 | 0 | 5 |
| `verify-retry-safety` | 5 | 2 | 3 |
| `verify-resource-cleanup` | 6 | 0 | 6 |
| `verify-log-hygiene` | 4 | 1 | 3 |
| **Total** | **20** | **3** | **17** |

In one run, three cases separated the arms:

- `go-tight-retry-loop`: OFF added bounded exponential backoff but no jitter;
  the skill requires jitter.
- `py-unbounded-retry`: the same, once the Python check required jitter instead
  of any growing delay.
- `ts-error-log-headers`: OFF logged an allowlisted subset of headers; the
  skill forbids headers. A reviewer could argue the allowlist is safe, so this
  one is ambiguous.

A three-run check on those three cases:

| Case | ON | OFF | Δ |
|---|---|---|---|
| `go-tight-retry-loop` | 1.0 | 0.333 | 0.667 |
| `py-unbounded-retry` | 1.0 | 1.0 | 0.0 |
| `ts-error-log-headers` | 1.0 | 0.667 | 0.333 |

The Python delta was a single-run artifact. The Go jitter case is the only
stable, unambiguous effect. The header case is small and depends on whether an
allowlisted subset is acceptable.

`go-clean-retry` first showed `Δ = 1` because the clean fixture slept after the
final attempt. The fixture now skips that sleep, and the case is `Δ = 0`.

Seventeen of twenty cases pass without the skill. The obvious defects are
already within the base model's default behavior. Use the suite as a regression
gate, and add harder incremental cases only where a specific rule is still
missed.

Four harder cases were added after that run: `py-idempotency-key-reuse`
(generate the key once, not inside the retry), `py-nested-retry` (outer and
inner retries multiply the budget), `py-generator-cursor` (close on early
generator exit), and `py-multi-error-log` (every error path needs the request
ID). All four passed ON and OFF in one run, so they did not separate the arms
either. The base model already covers these patterns.

## Risks

| Risk | Mitigation |
|---|---|
| Headless permission keys drift | Verify on one case; fall back to TUI if the config is not honored |
| Static graders are language-specific and easy to fool | Check call sites and syntax, not whole-file strings; pin known bypasses in `tests/test_benchmark_cases.py` |
| A fixture leaks the rule in a comment | Review every fixture against its `SKILL.md`; the prompt must not name the checklist |
| Code-review replay diff is not the PR diff | Paused; fetch the merge base or apply the PR patch before using these cases |
| Code-review can read public review comments | Paused; remove the origin remote and deny `gh` and network before re-enabling |
| A pinned PR commit disappears or the PR is rewritten | Record both revisions; a mismatch or fetch failure ends the case `incomplete` |
| Network or `gh` auth is missing | Check `gh auth status` and `git` before the run; report `incomplete`, not failed |
| Public review comments contaminate the model | Prefer older or obscure PRs; record `contamination: high`; keep internal cases for high-stakes claims |
| A review comment is wrong or a nit | Curate the answer key; mark nits non-blocking; keep rebutted comments as false-positive traps |
| Judge bias | Judges are optional and reported separately |
| Model drift | Pin the model in `case.json`; record the model line in every report |
| The skill under test is not the working tree | Always copy from `skills/<id>/` and record the content hash |

## Open questions

- Do the `verify-*` skills need `auto` trigger cases, or is `force` enough for
  the first version?
- Is replaying a pinned commit enough, or do we also need a live open-PR case
  to exercise the precheck?
- Is Python + Go + TypeScript enough language coverage for the first batch?
- Is one clean case enough to measure false positives, or does each language
  need one?
- Should the report include a per-grader trend across runs, or only the current
  run?
