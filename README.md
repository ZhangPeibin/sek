# SEK

**Shared Engineering Knowledge**

An engineering workflow and governance system for AI coding agents.

SEK gives an agent one place to read the rules a project follows, the planning
workflow a change goes through, and the CLI that installs both. Rules and skills
are versioned here as a whole; project business rules stay in the project.

## Contents

- [Why this repository exists](#why-this-repository-exists)
- [Quick start](#quick-start)
- [How rules load](#how-rules-load)
- [Precedence](#precedence)
- [CLI](#cli)
- [Repository layout](#repository-layout)
- [Skills](#skills)
- [Stack expectations](#stack-expectations)
- [Development](#development)
- [Contributing](#contributing)
- [Versions](#versions)
- [Decisions](#decisions)

## Why this repository exists

Each project used to carry its own copy of "how we review code", "how we wrap Go
errors", and "where Flutter state lives". The copies drifted, so an agent moving
between projects followed different rules for the same task. This repository is
the single source an agent reads.

Planning drifts the same way. Every project invents its own requirement format,
spec template, and definition of ready. `skills/plan-it/` turns that into
one workflow with fixed artifacts and recorded approvals.

## Quick start

Requirements: `git`, plus Python 3.11 or newer. The install script installs
`uv` when it is missing and uses that `uv` to provide Python.

```sh
# Once per machine.
curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
sek update

# Once per project.
cd your-project
sek setup
```

`sek update` downloads the rules into `~/.sek/cache`. `sek setup` installs the
skills once per user, then imports the project's rules into `.sek/rules/` and
adds one managed block to `AGENTS.md`. The project's own instructions stay
outside that block. If `sek` is not found afterward, open a new shell so the
installer's `PATH` change takes effect.

## How rules load

`sek rules install` imports the team rules and one stack's rules, then records
them in the project's managed `AGENTS.md` block:

```text
<project>/
├── AGENTS.md                       # one managed block, other content preserved
└── .sek/
    ├── manifest.json               # source commit, stacks, files, hashes
    └── rules/
        ├── team/
        │   ├── ai-engineering-rules.md   # mandatory, read first
        │   ├── git.md
        │   ├── security.md
        │   ├── testing.md
        │   └── code-style.md
        └── tech/<stack>/            # architecture, error handling, testing,
                                     # and stack-specific rules
```

An agent working in the project follows this sequence:

1. Read `rules/team/ai-engineering-rules.md`.
2. Read the general team rules.
3. Read `rules/tech/<stack>/` for the stack in use.
4. Read the project's own instructions last, because they can add requirements.
5. Apply the rules to the current diff. When a project constraint prevents a
   rule, say so instead of ignoring it.

Read only the files the task needs. Load order is the reading sequence, not the
authority ranking; when two rules disagree, use the order in
[Precedence](#precedence).

## Precedence

When rules disagree, apply them in this order:

1. Team security rules in [`rules/team/security.md`](rules/team/security.md),
   unless the team records an explicit security review that approves an
   exception.
2. A project constraint the team has agreed on.
3. Other team rules in `rules/team/`, including
   [`rules/team/ai-engineering-rules.md`](rules/team/ai-engineering-rules.md).
4. Technology rules in `rules/tech/`.

A project constraint cannot override a security rule by itself. If a project
needs an exception, stop and get an explicit security review, then record the
decision in the project repository. A constraint is not permission to commit a
secret, skip authorization, or weaken input validation.

When a project constraint conflicts with a non-security team rule, follow the
project constraint and record the conflict in the project repository. If the
conflict shows the rule is wrong, open a pull request here.

## CLI

`sek` keeps a local rules cache, installs the skills once per user, imports the
applicable rules into each project, shows planning status, and publishes specs
and tickets.

| Command | Purpose |
|---|---|
| `sek` | Open the terminal planning tracker in an interactive terminal; otherwise print planning status text. |
| `sek dashboard` | Alias that opens the terminal planning tracker in an interactive terminal. |
| `sek doctor` | Check the local installation and project. Use `--json` in CI. |
| `sek agents start --confirm` | Start one interactive Codex CLI in the current directory in a new private tmux server. |
| `sek agents show RUN_ID` | Recheck a managed launch and print its current linkage evidence as JSON. |
| `sek agents list [--json]` | Observe Codex CLI sessions across local projects on macOS. |
| `sek runtime migrate rehearse <directory>` | Rehearse offline relocation into temporary storage. The copy is discarded after verification. |
| `sek runtime migrate inspect <directory>` | Check a private offline Mudi v1 snapshot and report counts only. |
| `sek status` | Show planning workspace status for the current project; `--json` prints the schema 1 document. |
| `sek update` | Refresh `~/.sek/cache` from the configured repository. |
| `sek setup` | Install skills, then import rules into the current project. |
| `sek rules install` | Import rules into the current project. |
| `sek rules list` | List cached team rules and stacks. |
| `sek skills install` | Install the skills once per user and link them into agent directories. |
| `sek skills list` | List installed skills. |
| `sek skills reinstall` | Remove what SEK installed, then install again. |
| `sek skills uninstall` | Remove the canonical copy, links, and state. |
| `sek publish github` | Mirror specs and tickets as GitHub issues. |
| `sek version` | Print the CLI version. |

Starting a session requires tmux and Codex CLI. Each confirmed invocation
starts a separate run. Use the returned attach command to enter it, then
detach with Ctrl-B followed by D. Exit Codex inside the session to finish.
Keep the run ID. If startup is uncertain, inspect it before retrying.
A launched pane can remain unlinked until Codex holds a unique rollout
with matching session metadata. Review indicates that the live identity
could not be confirmed. Neither state authorizes a stop or a retry.

Press **5** or enter **:agents** in the dashboard for local sessions.
Use **j/k** to select, **Enter** for details, **b** to follow a verified link and **r** to refresh. While open, Agents scans every
30 seconds. It reads only ~/.codex/sessions. The private
metadata cache at ~/Library/Application Support/sek/runtime/index.db can
be rebuilt from the source logs. During a dashboard session, an in-memory checkpoint lets the scanner
validate the previous bytes and parse just the appended records. A changed
prefix, partial last line or missing checkpoint triggers a full parse.
Unknown indicates missing or conflicting process evidence. Stale rows come
from a previous scan. Role labels alone do not link a workflow to a session.

The inspection command requires an offline copy with directory mode 0700
and state.db mode 0600. It checks handoff structure and ownership without displaying content. It does not import records,
authorize control or certify a cutover. Keep the original data and Mudi installation.

The core CLI and terminal tracker use only the Python standard library; there
is no GUI toolkit dependency. `sek status` delegates stage and gate judgments
to `skills/plan-it/scripts/workspace_status.py` so the checks have one
implementation; set `SEK_PLAN_IT_SCRIPTS` to override the script
directory. The terminal tracker shows each feature's completion flow across
spec readiness, ticket planning, implementation phase, commit, attempts, and
confirmation state.

In `sek status --json`, workspace `status` describes planning and ticket
`status` describes plan checkboxes. With implementation records, read each
ticket's `implementation` for its phase and the workspace's
`implementation.verified` and `implementation.total` for progress. The text
and dashboard summaries also show the following schema 1 fields.

- `implementation.integration` is `pending`, `failed`, `passed` or `unknown`.
  A failed workspace with every planned ticket verified raises integration
  attention, even when `execution.failed` is empty.
- `implementation.confirmation` is `unconfirmed`, `awaiting`, `confirmed` or
  `unknown`. A current `awaiting_confirmation` flag records a passing check.
  Completion requires a final `report_confirmed` event to display as confirmed.
  Older resumes could write `completed` without that evidence, so both outcomes
  remain `unknown` in that case.

These fields are absent with older status scripts or unreadable state. Check
`implementation.problems` for read errors.

### Diagnose an installation

Run `sek doctor` in the project directory to check the CLI release pin,
cache, imported stacks, managed rules and `AGENTS.md` block, installed skills
and planning workspaces. The command compares recorded commits and file
hashes without fetching, installing or repairing anything. It uses the same
planning script as `sek status`.

`sek doctor --json` writes a single object with `exit_code` and an ordered
`checks` array. Each check has the same `name`, `status` and `detail` as the
text report. An empty planning directory (`empty`) is healthy. A dependent
check marked `unknown` lacks enough evidence to judge. The first failure
determines the exit code even when later checks also fail. Success returns
0, general errors return 1, an unavailable cache returns 2 and conflicts
such as modified files or mismatched commits return 3.

### Install

The install script installs `uv` when missing, removes an older package named
`sek` if present, and installs the CLI:

```sh
curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
```

In a UTF-8 terminal at least 50 columns wide, the installer shows the SEK
cat alongside uv's own progress. During `sek update` and local installation,
a moving star shows activity. The success banner reports the actual skill
and rule counts. Use `NO_COLOR=1` for plain text. CI, redirected output, and
dumb terminals automatically skip the artwork.

If you do not want to pipe into `sh`, download the script first:

```sh
curl -fLsS https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh -o /tmp/sek-install.sh
sh /tmp/sek-install.sh
```

From a checkout:

```sh
uv tool install .
```

Without the script, with `uv` already installed:

```sh
uv tool install "git+https://github.com/ZhangPeibin/sek"
```

From PyPI, once published as `sek-cli`:

```sh
uv tool install sek-cli
pipx install sek-cli
pip install --user sek-cli
```

To upgrade after an earlier install, rerun the installer or run
`uv tool upgrade sek-cli`. Releases are tagged `vX.Y.Z` and published as GitHub
Releases with the wheel and sdist. To install or pin a specific release, set
`SEK_VERSION` when running the installer:

```sh
SEK_VERSION=v0.2.0 sh /tmp/sek-install.sh
```

The installer saves the release tag in `~/.sek/release`. In any new shell,
`sek update` uses that tag in the selected rules repository. The tag must
exist and its `pyproject.toml` must declare a `project.version` matching the
installed CLI. A conflict leaves the existing cache and rules intact.
Rerun the installer without `SEK_VERSION` to resume following the configured
ref. An explicit `SEK_INSTALL_SPEC` takes precedence and also clears the pin
after a successful install.

Check the installed version with `sek version`. If an earlier install used the
`sek` distribution name, the installer replaces it automatically. To do it by
hand:

```sh
uv tool uninstall sek
uv tool install --force "git+https://github.com/ZhangPeibin/sek"
```

### Refresh the cache

```sh
sek update
```

`sek update` fetches `rules_repo` at the pinned tag or `rules_ref` and records the commit in
`~/.sek/metadata.json`. The rules land in `~/.sek/cache`. It creates
`~/.sek/config.toml` on first use. Use Git's credential manager for private
repositories. For remote URLs, SEK omits user information, query strings
and fragments from its output, new cache metadata and project manifest.
Existing caches and manifests are refreshed on the next successful update
and rule installation. SEK leaves your configured repository URL unchanged.

### Import rules

```sh
sek rules install --dry-run           # preview changes without writing
sek rules install                     # detect the stack
sek rules install --stack go,rust     # choose stacks explicitly
sek rules install --team-only         # team rules only, no stack rules
```

Use `--dry-run` with any stack selection to list files that would be added,
updated or deleted, including legacy imports, the manifest and the managed
block in `AGENTS.md`. It leaves the project and cache unchanged and reports
the same conflicts (exit 3) and missing or stale release cache (exit 2) as
installation.

`--stack` and `--team-only` are mutually exclusive. Without either flag,
detection looks for these markers:

| Stack | Marker |
|---|---|
| Go | `go.mod` |
| Rust | `Cargo.toml` |
| Python | `pyproject.toml`, `requirements.txt`, or `Pipfile` |
| Flutter | `pubspec.yaml` |
| React | `package.json` with a `react` dependency |

A plain `package.json` selects no stack.

`sek rules install` copies rules only. Rules are selected per project by stack,
so they belong to the project. Skills are the same everywhere, so they install
once per user.

It makes no network request. A second run with unchanged inputs produces no
diff. It refuses to overwrite unmanaged files or locally modified managed files,
and it exits with code 3 instead of guessing.

### List rules

```sh
sek rules list
sek rules list --stack go
```

Lists the cached team rules and stacks, optionally limited to one stack.

### Install skills

```sh
sek skills install                          # detect agents and link the skills
sek skills install --agent claude-code,opencode
sek skills install --agent all              # all four host directories
sek skills install --copy                   # copy instead of symlink
sek skills list
sek skills reinstall                        # remove what sek installed, then install again
sek skills reinstall --force                # also replace paths sek did not install
sek skills uninstall                        # remove the canonical copy, links, and state
```

The canonical copy is `~/.agents/skills/<skill>/`. A skill folder includes
`SKILL.md` and, when it needs them, `workflow.yaml`, `references/`, and
`assets/`, so it works without a project import.

Links go into the host directories that exist:

| Agent | Directory |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| Cursor | `~/.cursor/skills/` |

State is in `~/.sek/skills.json`. A second install with the same inputs produces
no diff. An existing directory that SEK did not create is refused with exit code
3; pass `--copy` when symlinks are not usable.

`sek skills uninstall` removes the canonical copy, every recorded link, and the
state file. It refuses with exit code 3 when a copy or a link was changed by
hand, so unmanaged edits are never deleted silently.

`sek skills reinstall` runs the same removal, then installs every skill in the
cache again. `--force` also replaces a path at a skill name that SEK did not
install, such as a hand-made symlink, and removes locally modified copies.

### Set up a project

`sek setup` runs `sek skills install` and then `sek rules install`:

```sh
sek setup
sek setup --agent opencode --stack go
sek setup --team-only
```

The two steps stay separate commands; `setup` is the shortcut.

### Publish to GitHub

Plans stay local under `.sek/planning/<requirement>/` by default. The workflow
records the choice as `publish: local` or `publish: github` in
`metadata/workflow.yaml`.

To mirror specs and tickets as GitHub issues:

```sh
sek publish github --workspace shared-approval
sek publish github --workspace shared-approval --dry-run
```

- Only `specs/` and `tickets/` are published. The requirement brief, code plan,
  and consistency report stay local.
- Files remain the source of truth. Re-running updates the issue bodies; edits
  made on GitHub are overwritten on the next publish.
- Issue numbers are recorded in `.sek/planning/<requirement>/metadata/github.json`.
- A spec or ticket removed from the workspace closes its issue with a comment.
- Labels are `sek:spec` and `sek:ticket`; the CLI creates them when missing.
- Blocked-by references are rewritten to issue numbers on a second pass.
- The command needs the `gh` CLI, authenticated with `gh auth login`.

### Configuration

`sek update` creates `~/.sek/config.toml` on first use:

```toml
rules_repo = "https://github.com/ZhangPeibin/sek.git"
rules_ref = "main"
```

`SEK_RULES_REPO` and `SEK_RULES_REF` override those values for one run.
A pinned release takes precedence over both `rules_ref` and `SEK_RULES_REF`.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. |
| 1 | General error: configuration, a missing `git` or `gh`, or no subcommand. |
| 2 | Rules cache missing or incomplete (run `sek update`), or invalid command-line arguments. |
| 3 | Conflict or invalid data: an unmanaged or locally modified path, a malformed `AGENTS.md` block, an unsafe symlink, or malformed workspace status output. |

## Repository layout

```text
sek/
├── AGENTS.md                  # instructions for agents working on this repository
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── install.sh
├── pyproject.toml
├── src/sek/                   # CLI core and terminal UI (standard library)
│   └── tui/                   # terminal planning tracker
├── tests/                     # CLI tests at the entry seam
├── skills/
│   ├── plan-it/
│   ├── quick-change/
│   ├── code-review/
│   ├── tech-select/
│   ├── verify-log-hygiene/
│   ├── verify-timeouts/
│   ├── verify-retry-safety/
│   └── verify-resource-cleanup/
├── rules/
│   ├── team/
│   └── tech/{go,flutter,python,react,rust}/
├── benchmark/
│   ├── kit/                   # tmux and headless harness
│   ├── plugins/               # one benchmark per skill
│   ├── __main__.py            # list, run, batch, smoke
│   └── plan-it/       # the planning benchmark, separate effort
├── tools/
│   ├── metrics/               # rule token counts for this repository
│   ├── lint/                  # rule and skill file checks
│   └── validate-rules/        # A/B rule regression skill
├── docs/
│   ├── cli-plan.md
│   ├── skill-evaluation.md    # how to measure a skill
│   ├── agents/
│   └── feature/{v0.2,v0.3,v0.4,v0.5,v0.6,v0.7}/
└── .github/workflows/rules-lint.yml
```

- `rules/` holds what an agent applies to a project's diff. A change to a rule is
  a change to every project that imports it.
- `skills/` holds workflows an agent loads when the task calls for one. They
  install once per user because they do not vary by project.
- `benchmark/` measures a skill against fixed cases. `benchmark/plugins/` holds
  one plugin per skill, and `benchmark/__main__.py` runs them. It is not a rule
  and not part of the CLI.
- `src/sek/` holds the CLI. `docs/cli-plan.md` is its specification.
- `docs/skill-evaluation.md` collects how Anthropic and OpenAI measure a skill:
  baseline arms, graders, repeated runs, and the scorecard this repository's
  benchmark aims for.
- `tools/` holds maintenance tooling for this repository, not rules for
  projects.

There is no `projects/` directory. Project rules live with the project.

## Skills

- `plan-it` turns a requirement into an approved, traceable plan under
  `.sek/planning/`. It runs Requirement, Code Plan, Specs, Tickets, and Final
  Check in order. Each stage passes a fresh-context verify gate. Requirement,
  Plan, and Report are the three approval gates; Code Plan and Specs are
  verify-only.
- `quick-change` is the lightweight path for small, well-defined changes. It
  runs Understand, Implement, Verify, and Report without formal planning
  artifacts or stage approvals, keeps the shared Team, Technology, and Project
  rules, escalates to Plan It when scope or risk exceeds its boundary,
  and hands off approved planning workspaces to `make-it`.
- `make-it` executes an approved plan-it planning workspace in
  dependency order, using a task worktree, per-ticket commits, independent
  verification, separate implementation state, and a confirmation-gated
  report.
- `code-review` reviews a pull request against the team's standards, with
  parallel reviewers and validated findings.
- `tech-select` reads the codebase and compares implementation routes for
  a stated goal, then returns one proposal with constraints, trade-offs, and a
  recommendation.
- `verify-log-hygiene` checks that error logs carry the request ID and never
  carry the request body.
- `verify-timeouts` checks that every outbound call in the diff has a finite
  deadline.
- `verify-retry-safety` checks that retries are bounded, backed off, and safe to
  repeat.
- `verify-resource-cleanup` checks that files, connections, locks, and processes
  are released on every path.

Each skill's `SKILL.md` states what it does. `plan-it`, `quick-change`,
and `make-it` are user-invoked: you start them by name. `plan-it`
writes its plan under `.sek/planning/`; `quick-change` applies the rules
directly to small changes and escalates when the work outgrows the lightweight
path; `quick-change` hands approved planning workspaces to `make-it`, which
executes a plan with separate worktree commits and progress state. The rules
still constrain how the planned work is implemented.
The planning benchmark under `benchmark/plan-it/` runs the Plan It
workflow end to end.

## Stack expectations

Each directory under `rules/tech/` holds the rules for one stack. Before review,
at minimum:

| Stack | Required |
|---|---|
| Go | `go build ./...`, `go vet ./...`, and `go test ./...` pass. |
| Flutter | `flutter analyze` is clean; widgets do not fetch data; business logic is not in `build`. |
| Python | Formatting and linting pass; `pytest` passes; no `except` block swallows an error. |
| React | Typecheck and lint pass; no fetch in render; every `useEffect` has correct dependencies. |
| Rust | `cargo fmt --check`, `cargo clippy -- -D warnings`, and `cargo test` pass. |

## Development

```sh
uv sync
uv run pytest
python3 tools/lint/check_rules.py
```

`uv run pytest` runs the CLI tests. `tools/lint/check_rules.py` checks rule and
skill files the same way CI does.

## Contributing

All changes arrive through pull requests. Branch names and commit messages
follow [`rules/team/git.md`](rules/team/git.md). Review follows the `code-review`
skill in [`skills/code-review/SKILL.md`](skills/code-review/SKILL.md). Read
[CONTRIBUTING.md](CONTRIBUTING.md) for the rule format and quality bar.

A rule is written for an agent, not for people. Every rule is a direct
instruction ("Do X", "Do not do Y") so the agent can apply it to a diff without
guessing. A rule that needs human interpretation, organizational context, or a
follow-up question is a defect; fix it before merging.

## Versions

The repository is released as a whole, not per rule. Releases are Git tags such
as `v0.1.0`. See [CHANGELOG.md](CHANGELOG.md) for what changed.

To pin a project to a stable release, read the files at a tag:

```sh
git clone --branch v0.1.0 --depth 1 <repository-url>
```

Do not copy rules from `main` if you need a stable version.

## Decisions

These are settled choices, recorded here so they are not reopened per pull
request:

- Documentation is written in English, matching the code and agent tooling.
- The license is MIT.
- `rules/team/git.md` fixes `main`, pull requests, and the `<type>/<short-description>`
  branch name; longer-lived branches and the release strategy are left to each
  project.
- Rules are instructions for agents. Human-facing explanation belongs in
  `docs/`, not in `rules/`.

### Dashboard controls

Run `sek` in a terminal at least 80 columns wide and 24 rows high for the
panel view. Smaller terminals use the compact layout. The dashboard separates
delivered workspaces, verified tickets and passed integration checks. A finished
plan alone contributes no delivered workspace. The specialist review count uses
the latest result for each configured reviewer and scope. Missing reviews are
shown as unrecorded. These results come from SEK records, independent of GitHub
pull request reviews.

The chart orders verified tickets by completion time across the project, with
implementation above verification. Both include retries and exclude time
waiting between attempts. A dash indicates an incomplete timing record.
Wide terminals also show ticket duration bars scaled to the longest recorded
duration in the selected workspace.

- Press **e** to open the selected ticket’s latest verification attempt.
  The dashboard shows the verifier’s recorded checks separately from planned
  acceptance criteria. A retry includes a separate summary of the previous
  failure. Criteria cited in the note appear first. Older status
  scripts may supply only the ticket scope. Use **↑/↓** for earlier attempts
  and **Enter** to page through long evidence.
- Press **c** to inspect reviews for the selected workspace or feature.
  During planning, this opens the current stage's reviewer. During implementation,
  it selects a current failure or conflict, then an active check, then integration
  in order of priority. **↑/↓** browse attempts, **Enter** pages long checks,
  and **c** or **Esc** returns to the overview.
- Press **p** to inspect the workspace's GitHub pull request alongside local
  delivery evidence. Use **↑/↓** to browse checks, **r** to refresh and
  **p** or **Esc** to return. Failed checks appear first.
- Use **↑** and **↓** or **j** and **k** to choose a workspace. **Tab**
  switches between workspaces and tickets.
- In the panel view, **s** switches between duration and ID order while
  keeping the selected ticket. **Enter** moves into tickets, then toggles
  the workspace document list.
- Use **/** to filter workspaces and **Home** to locate a project blocker.
  Filtering leaves project totals and recent activity unchanged.
- Use **PgDn** for the full workflow, **PgUp** to page back and **Esc**
  to return to the overview. **?** opens help and **q** quits.

#### GitHub pull requests

The panel view looks for a single distinct `PR #123` reference in the selected
workspace's integration checks and next step. It uses the local GitHub.com
`origin` remote. For a missing or ambiguous reference, type `:pr 123` and
press **Enter** to select a PR for that workspace for this session. Use
`:pr auto` to restore detection.

While the overview or PR panel is visible, SEK queries GitHub in the
background and caches results in memory for five minutes. It uses
`gh api` when installed, or anonymous HTTPS for public repositories when
`gh` is absent. Set `SEK_GITHUB_OFFLINE=1` to disable these requests.
The compact view, plain text and `sek status --json` stay local.

The PR panel counts tickets handed off for verification or verified as
developed. Independent verification requires a passing ticket with distinct
implementer and verifier names recorded in the latest attempt. For older
status scripts, only explicit `agent / model` pairs count. Model names
alone cannot establish independence. GitHub CI counts checks and commit
statuses on the displayed PR head. A PR description with the heading
`## Security-sensitive change — human review required` flags a separate
human review requirement. A GitHub approval never satisfies that requirement
in SEK. This view cannot approve a report, record a review or merge a PR.

#### Agent operations

Use the command palette to request an operation. The confirmation shows the
project and the exact target. Press uppercase **Y** to authorize or **Esc**
to cancel. Enter alone does not authorize an operation.

- `:start` starts Codex in the dashboard project.
- On Agents, select a session and use `:resume`, `:handoff` or `:stop RUN_ID`.
- Use a task ID from Timeline with `:cancel ID`, `:retry ID`, `:reconcile ID`,
  `:continue ID` or `:delete ID`. Deletion is irreversible.

### Codex continuity

Use these commands from the project directory. Each confirmed start, resume
or continuation launches an interactive Codex CLI in its own tmux server.
Use the returned attach command to enter it. No prompt is sent on start.

```sh
sek agents start --workspace my-feature --ticket T01 --role implementer --confirm
sek agents show RUN_ID
sek agents stop RUN_ID --session SESSION_ID --confirm
sek agents resume SESSION_ID --confirm
sek handoff create SESSION_ID --confirm
sek handoff list
sek handoff show TASK_ID
sek handoff cancel TASK_ID --confirm
sek handoff reconcile TASK_ID --confirm
sek handoff retry TASK_ID --confirm
sek handoff continue TASK_ID --confirm
sek handoff delete TASK_ID --confirm
```

Stop sends a single exit request only for a verified idle Codex process. Check the outcome separately.
Writer and checker assignments require a workspace. Implementer and verifier
assignments also need a ticket. Open Workflow with g or Agents with 5.
Only confirmed live bindings appear. Planning records remain untouched.

Add `--run RUN_ID` to handoff creation while a managed source is linked
to carry its assignment into the successor. Verify the new session separately.
Timeline (4) shows handoffs for the current project, newest first.

Creating a handoff authorizes one detached Codex invocation. This may incur
provider charges and expose source context to your configured model. The
worker waits up to two hours for the source to close. Exit the original
Codex normally. The worker uses a read-only sandbox and ephemeral execution,
with a 30-minute generation limit. It validates the response before publishing
a private handoff.md. Cancellation only affects this worker's generation.
Retry creates a new task for failed or cancelled work. Interrupted work
requires investigation. Continuation is single-use. Review uncertain launches
manually. Delete permanently removes a resolved task and its unclaimed result.

### Offline archive rehearsal

Use separate private directories (0700) for a quiescent source snapshot and
archive root. The archive is read-only history, independent of active sessions.
Do not run on live stores. Unresolved runs, unknown argument layouts or
unverifiable artifact paths require manual review. Keep the original installation.

```sh
sek runtime migrate inspect SOURCE
sek runtime migrate rehearse SOURCE
sek runtime migrate stage SOURCE ARCHIVE v1 --confirm
sek runtime migrate verify ARCHIVE v1
sek runtime migrate activate ARCHIVE v1 --confirm
sek runtime migrate rollback ARCHIVE v1 --confirm
```

Activation changes only the archive pointer. Rollback requires the currently
active ID. Neither operation restarts tasks or imports process authority.
