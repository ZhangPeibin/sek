# Changelog

All notable changes to this repository are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This repository uses [Semantic Versioning](https://semver.org/). The repository is versioned as a whole; individual rules are not versioned.

## Versioning

| Change | Version bump |
|---|---|
| New rule or new file | Minor, for example `v0.1.0` to `v0.2.0` |
| Correction to wording, example, or link | Patch, for example `v0.1.0` to `v0.1.1` |
| Rule that changes behavior or removes a requirement | Major |
| First stable release | `v1.0.0` |

Every release updates this file and gets a Git tag. The tag name matches the version, for example `v0.1.0`.

## [Unreleased]

- Add Codex observation, managed launches, verified role links, detached handoff and offline archive rehearsal.

### Added

- `sek` now shows a terminal dashboard with recorded implementation and verification times, delivery progress, recent activity, and sortable tickets. Press `PgDn` for the full workflow.
- `tools/release.sh`: one-command release flow that bumps `pyproject.toml`, `src/sek/__init__.py`, and `CHANGELOG.md`, runs tests, opens and merges a release PR, and pushes the `vX.Y.Z` tag; supports `--dry-run`, `--no-merge`, and `--skip-tests`.
- `release` workflow and release upgrades: pushing a `vX.Y.Z` tag checks that the tag matches `__version__`, runs the test suite, builds the wheel and sdist, and creates a GitHub Release; `install.sh` accepts `SEK_VERSION` to install a pinned release.
- Terminal planning tracker: use implementation phases for the feature completion flow, including verified progress, failed and blocked states, per-ticket commit and attempt details, awaiting-confirmation status, and implementation-phase columns in the board and flow views. `workspace_status.py` exposes per-ticket implementation commit, attempts, note, and `awaiting_confirmation`.
- `skills/quick-change/`: recognize approved `.sek/planning/` workspaces and recommend `make-it` for them instead of running them under Quick Change, while continuing to escalate larger unplanned work to Task Definition.
- `benchmark/plugins/implement/`: workflow cases for an approved ticket implementation, a blocked-dependency preflight stop, a malformed implementation-state stop, a resume that preserves a verified ticket commit while finishing the next ticket, a resume that resets a failed ticket state, an unresolved spec open-question stop, a stale-approval hash mismatch stop, a two-ticket dependency-order run, and a verification failure that retries once and stops failed. The grader checks task worktree and conventional commits, approved planning artifact integrity, implementation state, the confirmation gate, the written report, and committed behavior; `prepare.py` initializes each fixture repository and seeds the resume worktree and states.
- `benchmark/plugins/quick-change/`: workflow cases for a localized fix, an unavailable staging verification check, and a critical cross-service escalation that must preserve unfinished edits. The headless benchmark now attaches user-invoked skills with `--file`, detects the skill marker in attached or read skill files, and merges active provider credentials from OpenCode's local credential table into the scratch home.
- `skills/quick-change/`: a user-invoked lightweight workflow for small, well-defined changes. It guides Understand, Implement, Verify, and Report without formal planning artifacts or stage approvals, follows the shared Team, Technology, and Project rules, and escalates to Task Definition when scope or risk exceeds the Quick Change boundary.
- `sek status` and `sek status --json`: the schema 1 planning read model for a project's `.sek/planning/` workspaces, extended with a project summary, Feature and Ticket structure, spec readiness, acceptance checkbox progress, and derived Ticket status. Stage and gate judgments live in `skills/task-definition/scripts/workspace_status.py`, which reuses the task-definition checks and reports pending, in-progress, awaiting-approval, verified, approved, and needs-attention stages, attention items, published issue numbers, and update times.
- `sek` and `sek dashboard`: open the standard-library terminal planning tracker in an interactive terminal; non-interactive bare `sek` prints planning status text and non-interactive `sek dashboard` asks for an interactive terminal. The former PySide6 desktop interface, desktop extra, and PySide6 installer step are removed.
- Terminal planning tracker: `src/sek/tui/` renders the project overview and workspace-to-Feature-to-Ticket hierarchy with status colours, attention and error display, refresh, scrolling, terminal-control sanitization, resize redraw, and clean terminal restoration; covered by `tests/test_tui_render.py`, `tests/test_tui_state.py`, `tests/test_tui_app.py`, and `tests/test_tui_entry.py`.
- `tests/test_workspace_status.py`, `tests/test_status.py`, `tests/test_install_script.py`, and `tests/test_architecture.py`: cover status hierarchy derivation, the CLI JSON and text entry, plain installer behavior, and the no-GUI-toolkit boundary.
- `skills/task-definition/references/verify/` and `skills/task-definition/assets/verification.md`: the fresh-context verification gate. `protocol.md` holds the L1/L2/L3 levels, verdict, record format, and common rules; one gate file per producing stage holds that stage's questions and input slice. The design is in `docs/feature/v0.8/task-definition-verify-gates/`.
- `skills/task-definition/scripts/record_approval.py`: writes an approval entry with artifact hashes, marks the stage approved, drops old stage artifact lists, and invalidates an entry. It refuses to record a gate until its verification records pass.
- `tests/test_task_definition_checks.py`: a clean workspace plus seeded defects across the stage checks, verification records, approval coverage, report result, and legacy state.
- `tests/test_task_definition_approval.py`: records the three gates, refuses an approval before verification, invalidates an entry, and drops old stage artifact lists.
- `docs/verification/2026-12-14-task-definition-verify-gate-smoke.md`: a fresh-context Spec verifier found an L2 state-transition gap and an L3 evidence gap, and the verification record passed `check_verify.py`.
- `benchmark/task-definition/dryrun-cases/` and `dryrun-fixture/`: three cases and a small runnable Python service for the ticket-comprehension dry run. `checks/dryrun.py` gives one ticket to a fresh agent with the skill off and records whether it cites the ticket and an acceptance criterion.
- `docs/verification/2026-12-14-task-definition-regrade-v2.md` and its `summary.json`: the same 24 workspaces regraded with the atomic checks. Protocol stayed at 10/24; facts fell from the old mixed recall to 6/39; issues to 6/81.
- `benchmark/task-definition/checks/protocol.py`: one completion contract shared by the harness and the grader. `status: done` with a dangling approval id is now `invalid-done`, not done.
- `docs/verification/2026-12-14-task-definition-baseline.md` and its `summary.json`: eight core cases, three runs each, measured on the working-tree skill. Twenty of twenty-four runs finished; ten passed protocol. Every protocol failure is a stage pointing at an approval id that was never written, so the next change should generate the state file with a script.
- `docs/verification/2026-12-13-task-definition.md`: the three-batch baseline for the task-definition benchmark, including the two-stage result and the known issues.
- `benchmark/plugins/` and `benchmark/__main__.py`: one plugin per skill, with headless and TUI adapters, ON/OFF skill activation, repeated runs, and deterministic graders. Five plugins ship: `verify-timeouts`, `verify-retry-safety`, `verify-resource-cleanup`, `verify-log-hygiene`, and `code-review`. The code-review cases replay real GitHub PRs at pinned commits. The design is in `docs/feature/v0.7/skill-benchmark/plan.md`.
- `docs/skill-evaluation.md`: how Anthropic and OpenAI measure a skill, a scorecard, common mistakes, and source links.
- `benchmark/kit/`: the shared harness for benchmarks that drive an interactive agent. It starts the agent in tmux, returns each turn as a structured `Turn`, applies policy actions, and records the screen log, summary, and workspace. The task-definition benchmark now supplies only its policy, cases, CLI, and grader.
- `benchmark/task-definition/ batch --jobs N` runs cases concurrently. The default stays serial because parallel runs share the provider and skew timing. `max_turns` is now enforced and reports the reason `turns`.
- `benchmark/task-definition/`: a scripted user drives a real OpenCode TUI in tmux, approving and answering what the screen shows. Nineteen cases ship, seventeen with seeded defects, plus a grader for protocol, coverage, keyword recall, and false positives. `clean-version-flag` reaches `status: done` in about 5 minutes; `mirror-notes` stops at a cycle cap after five Change Proposals. The design is in `docs/feature/v0.5/task-definition-benchmark/plan.md`.
- `sek skills reinstall`: removes the skills and links SEK recorded, then installs every cached skill again. `--force` also replaces a path at a skill name that SEK did not install, such as a hand-made symlink.
- `skills/verify-log-hygiene/`: checks that error logs include the request ID and never carry the request body, headers, or user-supplied payload.
- `skills/verify-timeouts/`, `skills/verify-retry-safety/`, and `skills/verify-resource-cleanup/`: diff-scoped checks for outbound deadlines, bounded retries with idempotency, and resource release on every path. Each reports violations at `file:line`, then fixes them.
- `sek publish github`: mirrors specs and tickets as GitHub issues, with marker-based updates, blocked-by issue links, and issue numbers in `metadata/github.json`. Files remain the source of truth.
- `sek skills uninstall`: removes the canonical skill, every recorded agent link, and `~/.sek/skills.json`. A changed copy or link is refused with exit code 3.
- The task-definition workflow and its skills under `skills/task-definition/`. `sek skills install` installs them once per user under `~/.agents/skills/`, linked into the detected agent directories.
- `sek` Python CLI under `src/sek/` with cache update, rule listing, project import, and a managed `AGENTS.md` block. See `docs/cli-plan.md`.
- CLI tests at the entry seam in `tests/`.
- Python architecture rules 19 and 20: validate parsed data shape at the boundary, and check symlinks before resolving paths.

- Python rules: `tech/python/architecture.md`, `tech/python/error-handling.md`, `tech/python/testing.md`.
- Rust rules: `tech/rust/architecture.md`, `tech/rust/error-handling.md`, `tech/rust/testing.md`.
- `tools/skills/validate-rules/`: a skill that runs a multi-agent A/B rule regression test on this repository and writes a verification report.
- `docs/verification/d908744.md`: the first A/B validation report for the current rules.
- `team/ai-engineering-rules.md`: mandatory AI engineering principles, read before any other rule.
- Flutter testing rules: `tech/flutter/testing.md`.
- React testing rules: `tech/react/testing.md`.
- Code style rules: `team/code-style.md`.
- `tools/lint/check_rules.py` and `.github/workflows/rules-lint.yml`: an objective check for file names, headings, required sections, relative links, and the mandatory-file reference, run on every pull request.
- `tools/lint/check_rules.py` fails when a `skills/*/` directory is not named in `README.md`, so a skill cannot ship undocumented.
- `docs/verification/2026-12-16-task-definition-benchmark-rewrite.md`: the v3 task-definition harness rewrite and the first two complete seeded runs, `oncall-notify` (1681s, 11/18) and `ingest-retry` (2299s, 13/22), both `done` with protocol pass.
- `docs/verification/2026-12-17-task-definition-coverage.md`: all 19 cases ran once under the rewritten harness; 18 reached `done` with protocol pass, and `billing-proration` stopped at the cycle cap after four Change Proposals.

### Fixed

- The task-definition scripted user answers question tool panels through their options or free-text mode, reads clipped panels without a visible footer, ticks recommended options on multi-select panels before submitting, answers the skill's prose approval prompt with the approved words, and refuses stage and Change Proposal approvals until the gate drafts exist. Approval detection requires a gate object, so "Approve these seams" and "an approved deletion" stay ordinary questions. The runner accepts a leading `@skill-id` mention from the popup, confirms the prompt started the session, ignores spinner animation when detecting stalls, and ends silent runs as `stalled` after 900s.
- The task-definition grader credits contradictions resolved in the brief or a Change Proposal, reads answer-key `stage_markers` for `stage-issue`, and folds duration synonyms such as `one week` and `7-day`.
- The task-definition benchmark grades facts with their numbers and units, requires issues to land in a finding, reads questions from the harness transcript, and reports clean cases as `n/a`. The summary is schema 2 with pass counts and Wilson intervals per dimension; it no longer averages facts and issues into one score or turns a clean case into `0.0`.
- The scripted user no longer approves a quiet screen. It answers a question with the answer key's value and approves only after the stage's artifacts exist, so the benchmark stops pre-authorising the decisions it measures.
- `pyyaml` is a dev dependency, so `uv sync --extra dev` installs the grader's parser.
- Four harder benchmark cases: `py-idempotency-key-reuse`, `py-nested-retry`, `py-generator-cursor`, and `py-multi-error-log`. All four passed ON and OFF in one run, so they do not separate the arms yet.
- Headless benchmark runs use a scratch `HOME`/`XDG` with only the provider auth and config, so the workspace skill is the only skill source. The report records `skill_calls`, `skill_loaded`, `session_id`, tokens, and cost from the exported session. ON must load the marked workspace skill; OFF must not, and its prompt no longer names the skill.
- `.github/workflows/tests.yml`: runs the test suite and lists the benchmark plugins on every pull request.
- `benchmark/__main__.py --threshold`: gates ON at a pass rate, default `1.0`; OFF stays diagnostic.
- `benchmark/__main__.py --arm both` runs ON and OFF and writes `delta` in `summary.json`. A failing `prepare`, a non-zero `opencode` exit, and a malformed case are recorded as `prepare`, `error`, or `config` instead of crashing or grading as a pass. Temp workspaces are removed after the run.
- `py-unbounded-retry` now requires jitter, not just a growing delay, matching the retry-safety skill.
- The verify graders accept correct alternatives they used to reject: `AbortSignal.any` with the caller signal, exactly one retry layer, and `name := f.Name()` with `os.Remove(name)`. The clean Go timeout fixture no longer cancels the response body when `Get` returns.
- `benchmark/plugins/verify-*`: the graders inspect syntax and call sites instead of substrings, so a comment or a wrong fix no longer passes and a correct fix with a different shape no longer fails. Clean cases require no changed file and `FINDINGS: 0`; the prompts ask for blocking findings. The code-review cases are paused until their replay diff and isolation are fixed.
- `tests/test_benchmark_cases.py`: pins the correct and wrong fix for each verify check, so a grader regression fails the suite.
- `batch` cases default to 120 interactions; the previous 30 cap stopped nine cases that had not failed.
- The grader rejects a strict-mode plan whose stages share one approval entry.
- Approval recording now requires reading the state file back: a stage id must resolve to an entry, and completion verifies every stage id and hash. Two pilot runs ended with a stage pointing at an approval that was never written.
- The task-definition workflow now has an explicit end: `status: done` in `metadata/workflow.yaml`, a closing step after the last stage, and a rule against filler output. A finished workspace is not reopened without a Change Proposal.
- `sek skills install` linked OpenCode skills into `~/.opencode/skills/`, which OpenCode does not read. The link now goes to `~/.config/opencode/skills/`; run `sek skills reinstall` once to move an existing link.
- The installer's closing hint told users to run the removed `sek import` command; it now prints `sek setup`.
- The imported `AGENTS.md` block told agents to run the removed `sek import`; it now points at `sek rules install`.

### Changed

- Renamed the `implement` skill to `make-it` across the skill directory, frontmatter name, workflow id, README, `quick-change` handoff, benchmark plugin skill reference, and tests.
- Renamed the `task-definition` skill to `plan-it`: directory, frontmatter name, workflow id, workspace state format (`plan-it@3`), `SEK_PLAN_IT_SCRIPTS`, CLI status lookup, `make-it` and `quick-change` references, benchmark directory and fixtures, tests, and active docs. No old-name aliases or fallbacks are kept; existing planning workspaces must update `workflow: task-definition@3` to `workflow: plan-it@3`.
- Terminal planning tracker layout: the left column is now a priority-grouped workspace navigation sidebar (`Workspaces N`, attention/active counts, status dot, truncated slug, attention marker, stage progress); the top keeps the project header plus a compact KPI strip; the right side shows one full-width, full-height view at a time (Workspaces detail, Board, Timeline, Flow) behind a tab bar and a persistent workspace context bar (title, requirement, status, stage rail, percent). Each view scrolls independently and switching views or workspaces resets scroll. The Flow view draws status-coloured node boxes per topological level with explicit blocker arrows instead of a flat text list, and narrow terminals stack the sidebar above the active view. Old single-page stacking helpers and dead layout code are removed.
- `task-definition` approval prompts and questions read like user-facing decisions: approvals summarize what is being approved and, after a revision or Change Proposal, what changed since the last approval, with file hashes kept out of chat; questions use plain business language without paths, hashes, or `artifacts`. The workflow opens with a three-checkpoint roadmap, asks only behavior-changing decisions, bundles inseparable details, and folds test-seam choices into Plan approval unless a new seam is added.
- `benchmark/task-definition/bench.py` is rewritten around the v3 skill's real controls: question panels, permission prompts, stage approval gates, and Change Proposal drafts. Policy tests use screen fixtures captured from real OpenCode runs. Case budgets are 1200 seconds per Feature plus 1200, from 2400s to 7200s.
- `task-definition` is user-invoked only: `SKILL.md` sets `disable-model-invocation: true`, the description states what the skill does instead of when to trigger it, the `## When to start` section and the `AGENTS.md` trigger are removed, and the trigger benchmark is dropped.
- `skills/task-definition/SKILL.md` is restructured into Read order, Workspace, Process, and Rules. The producing-stage loop points to `verify/protocol.md` and `approval-record.md` instead of repeating their rules. Publishing moves to `to-check.md`, the no-code rule moves to `to-spec.md` and `to-ticket.md`, and the verdict-disagreement rule moves to `verify/protocol.md`.
- `skills/task-definition/` references are trimmed to one source per rule: stage references drop duplicated Gate sections and point to verify guides, verify guides share `verify/protocol.md`, `reviewers.md` and `synthesizer.md` drop repeated sections, `approval-record.md` keeps one approval entry example, and `change-proposal.md` points to it for state invalidation instead of repeating it. `slice` is removed from `workflow.yaml`; each stage reference states its own verifier count.
- The task-definition workflow now runs five stages: Requirement, Code Plan, Specs, Tickets, and Final Check. Each producing stage passes a script check and a fresh-context verify gate. Approvals are recorded at Requirement, Plan (Tickets), and Report; Code Plan and Specs are verify-only. The one-pass Plan and the end-only Review are removed.
- `skills/task-definition/scripts/check_plan.py` takes `--stage requirement|code-plan|specs|tickets|all` and checks the stage that owns the artifact: brief sections and source, Feature rows and DAG, one Spec per Feature with AC surfaces, and ticket parents, criterion coverage, edges, and cycles.
- `skills/task-definition/scripts/check_verify.py` checks verification records: the stage and Feature, the verdict, the exact input slice, and every input hash. A `pass` with an L1 or L2 finding fails.
- `skills/task-definition/scripts/check_state.py` requires a v3 state with three approval gates, two verify-only stages, derived artifact coverage, one active approval per artifact, current hashes, fresh verification records, and a report whose result is `PASS`. Legacy two-stage states without a `workflow` key keep the older checks; any other missing key fails.
- Verification and approval are separate. Each stage verification runs in a fresh context. Findings use three levels: L1 asks the user, L2 is fixed and re-verified by the agent, and L3 is recorded and accepted at approval.
- The Spec verifier reads the Code Plan and that Spec. The ticket verifier reads that Spec and its tickets. Requirement reads the saved source and the brief. Final Check reads the whole chain.
- Final Check scales with the plan: one fresh-context reviewer for a single-spec plan, three for a larger plan, validation only for blocking candidates, and a Change Proposal only for a confirmed blocking finding. A change invalidates the affected stage and every downstream stage, which are re-verified and re-approved in order.
- `benchmark/task-definition/`: a run stops only when `status: done` and every stage is approved, so a candidate `done` written before the review ends no longer ends the run. The policy stops with `reason=quota` when the TUI reports a usage limit, instead of spending the remaining turns on approvals the model cannot answer.
- `benchmark/task-definition/`: `--skill local` copies the working-tree skill into the case workspace, so an edit is measured without `sek update` or a push. The default still measures the installed skill.
- `benchmark/task-definition/` prompts start with `@task-definition` so the scripted user invokes the user-only skill explicitly; the Trigger metrics are removed from the benchmark plan.
- `benchmark/task-definition/`: the grader grades seeded facts in the brief and the Specs, seeded issues in `reports/consistency-report.md` with an evidence line, and reports question coverage, Spec and Ticket hygiene, and product files written outside `.sek/planning/`. `summary.json` records the installed skill path and tree hash. `batch --runs 3` writes one directory per repetition, and `checks/summarize.py` rolls the graded runs into a batch `summary.json` with pass rate, detection, coverage, and sigma. The plan is `docs/feature/v0.6/task-definition-benchmark/plan.md`; the regrade of the existing workspaces is `docs/verification/2026-12-13-task-definition-regrade.md`.
- `skills/code-review/` now runs the multi-agent pipeline from Anthropic's review command: precheck, instruction discovery, four parallel reviewers, per-issue validation, then a filtered report. Model roles map to `deepseek-v4.1-flash` and `deepseek-v4-pro`, with a sequential fallback for hosts without subagents.
- Code review is a skill in `skills/code-review/`, loaded when the user asks for a review, instead of a team rule imported into every project. It adds a PR precheck, a do-not-flag list, and a confirmation step for every finding. `rules/team/code-review.md` is removed, so the always-loaded team rules drop by 665 tokens.
- `README.md` opens as SEK with the positioning goal: an engineering workflow and governance system for AI coding agents. The goal states the target, not only what ships today.
- `README.md` describes the repository as rules plus a CLI and a planning skill, not rules only. It now says what `skills/`, `src/sek/`, and `benchmark/` are, and the directory tree includes `src/`, `tests/`, `install.sh`, and `docs/`.
- Renamed the reviewer role references to `reviewers.md` and `synthesizer.md`. Each role exists once and the directory holds a single review stage, so the shorter names stay unambiguous.
- Renamed the task-definition stage references from `stage-N-<name>.md` to `to-<name>.md`: `to-requirement`, `to-code-planning`, `to-spec`, `to-ticket`, and `to-check`. `workflow.yaml` points at the new files, and the prose cross-references use the stage names instead of numbers.
- `tools/lint/check_rules.py` now checks `skills/` as well: every `reference:` in `workflow.yaml` resolves, every stage file is used, every template is referenced by a stage reference or a `verify.guide`, `SKILL.md` frontmatter carries `name` and `description`, and relative links and `references/`/`assets/` paths exist.
- Ticket decomposition now requires a ticket type, a one-line reason the ticket exists separately, merge tests for independent verification, and a Feature split rationale in the Code Plan.
- The approval state schema is documented as entries with ids, status, artifacts, and hashes, plus a stage summary that points at the active entries. The login example uses the same shape.

- Moved `workflow.yaml` into `skills/task-definition/` and removed the top-level `workflows/` directory. `sek skills install` now copies the skill directory as a whole.
- Renamed `tools/skills/validate-rules/` to `tools/validate-rules/`, so the product `skills/` directory has no same-named sibling under `tools/`.
- Moved the verification flow diagram to `docs/feature/v0.4/agent-workflows/verification-map.md`.
- `sek import` and `sek list` are now `sek rules install` and `sek rules list`. The old names are removed. `sek setup` installs skills and rules in one command.
- Skills install once per user with `sek skills install`. `sek import` no longer copies skills or workflows into each project; the next import removes the copies it created earlier.
- Moved `team/` and `tech/` under `rules/`. The CLI reads `rules/team/` and `rules/tech/` from the cache and still imports them into `.sek/rules/`.
- Moved the local cache from `~/.sek/rules/` to `~/.sek/cache/`, so the repository's `rules/` directory is not nested under a same-named cache folder. Run `sek update` once after upgrading.
- Moved stack rules under `tech/`: `tech/go/`, `tech/flutter/`, `tech/python/`, `tech/react/`, and `tech/rust/`. The load order, links, and token metrics use the new paths.
- Moved repository-maintenance tooling under `tools/`: `tools/metrics/` and `tools/skills/`. Only `team/` and `tech/` are rules for projects.
- All rules under `team/` and the stack directories now address coding agents only. `AGENTS.md`, `README.md`, and `CONTRIBUTING.md` state that the agent is the reader and the executor.
- Security rules now outrank project constraints. The root `README.md` requires an explicit security review before a project can override `security.md`.
- `team/git.md` now forbids discarding uncommitted work the agent did not create, requires a worktree check before editing, syncs to the actual base branch, and treats deployability and PR size as project or judgment calls rather than fixed rules.
- `tools/skills/validate-rules/` now runs a multi-agent A/B with a calibration gate, control and treatment runners, a red team, and blind pairwise judging. It also clarifies E2 and E3, adds Weak verdicts, uses `diff -ruN`, and strips fixture agent docs before runs.

### Removed

- Directory `README.md` files. The root `README.md` is the single entry point, and its precedence, directory tree, and stack expectations replace the per-directory indexes.

## [v0.1.0] - 2026-12-09

First release of the shared engineering knowledge repository.

### Added

- Root documentation: `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE`.
- Team rules: `team/git.md`, `team/code-review.md`, `team/security.md`.
- Go rules: `go/architecture.md`, `go/error-handling.md`, `go/testing.md`.
- Flutter rules: `flutter/architecture.md`, `flutter/state-management.md`.
- React rules: `react/component-design.md`, `react/hooks.md`.
- A `README.md` in each rule directory.

### Notes

- Rules are written in English.
- The repository is licensed under MIT.
- Later milestones add a CLI, agent skills, and an MCP server. None of these are part of this release.
