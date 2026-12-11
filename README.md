# SEK

**Shared Engineering Knowledge**

An engineering workflow and governance system for AI coding agents.

## What problem this repository solves

Each project used to carry its own copy of "how we review code", "how we wrap Go errors", and "where Flutter state lives". The copies drifted, so an agent moving between projects followed different rules for the same task. This repository is the single source an agent reads.

Planning drifts the same way. Every project invents its own requirement format, spec template, and definition of ready. `skills/task-definition/` turns that into one workflow with fixed artifacts and recorded approvals.

Project business logic stays in the project.

## Load order

A project's `AGENTS.md` loads these rules in a fixed order:

```text
<project>/AGENTS.md
    |
    |-- Mandatory
    |     └── rules/team/ai-engineering-rules.md
    |
    |-- General engineering
    |     ├── rules/team/git.md
    |     ├── rules/team/security.md
    |     ├── rules/team/testing.md
    |     └── rules/team/code-style.md
    |
    |-- Current project stack
          └── rules/tech/<stack>/
                ├── architecture.md
                ├── error-handling.md
                └── testing.md
```

Read the mandatory file first, then the general rules, then the directory for the stack in use. Read only the files the task needs and apply them to the current diff.

Load order is the reading sequence, not the authority ranking. When two rules disagree, resolve it with [Precedence](#precedence) below.

## What belongs here

- `rules/`: the reusable rules an agent applies to a project's diff.
  - `rules/team/ai-engineering-rules.md`: mandatory for every project, read before any other rule.
  - `rules/team/git.md`, `rules/team/security.md`, `rules/team/testing.md`, `rules/team/code-style.md`: general engineering rules.
  - `rules/tech/`: rules for one stack, in `rules/tech/go/`, `rules/tech/flutter/`, `rules/tech/python/`, `rules/tech/react/`, and `rules/tech/rust/`.
- `skills/`: workflows an agent loads when the task calls for one. `skills/task-definition/` turns a requirement into an approved, traceable plan under `.sek/planning/`. `skills/code-review/` runs a pull request review against the team's standards. `skills/verify-log-hygiene/` checks that error logs carry the request ID and no request payload.
- `benchmark/`: tooling that measures a skill against fixed cases. `benchmark/task-definition/` drives the planning workflow through a simulated user and grades the result. Not a rule and not part of the CLI.
- `src/sek/`: the Python CLI that installs rules and skills, refreshes the cache, and publishes specs and tickets.
- `tools/`: maintenance tooling for this repository, not rules for projects: `tools/metrics/` for token counts, `tools/lint/` for the rule and skill check, and `tools/validate-rules/` for rule validation.
- `examples/`: a complete planning workspace produced by the task-definition skill, kept as documentation.
- `docs/`: the CLI specification, the planning workflow design, and agent-facing rules for working in this repository.

Project-specific business rules stay in the project's own repository. Agent adapters and the MCP server come in later milestones.

## CLI

`sek` keeps a local rules cache, installs the skills once per machine, imports the applicable rules into each project, and publishes specs and tickets.

### Install

The install script installs `uv` when missing, then installs the CLI:

```sh
curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
```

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

The CLI requires Python 3.11 or newer and the system `git`.

If an earlier install used the `sek` distribution name, rerun the installer. It removes that package and replaces the `sek` executable automatically. To do it by hand:

```sh
uv tool uninstall sek
uv tool install --force "git+https://github.com/ZhangPeibin/sek"
```

### Use

```sh
sek update                 # refresh ~/.sek/cache from the configured repository
cd your-project
sek setup                  # install skills once, then import this project's rules
sek rules install          # rules only
sek rules list             # show cached team rules and stacks
sek rules list --stack go  # show the Go subset
sek skills install         # skills only
sek publish github         # mirror specs and tickets as GitHub issues
sek version
```

`sek rules install` flags:

```sh
sek rules install --stack go,rust   # choose stacks explicitly, skip detection
sek rules install --team-only       # import team rules only, no stack rules
```

Without `--stack` or `--team-only`, detection looks for these markers:

| Stack | Marker |
|---|---|
| Go | `go.mod` |
| Rust | `Cargo.toml` |
| Python | `pyproject.toml`, `requirements.txt`, or `Pipfile` |
| Flutter | `pubspec.yaml` |
| React | `package.json` with a `react` dependency |

A plain `package.json` selects no stack.

### What `sek rules install` writes

```text
your-project/
├── AGENTS.md                  # one managed block, other content preserved
└── .sek/
    ├── manifest.json          # source commit, stacks, imported files, hashes
    └── rules/
        ├── team/
        └── tech/<stack>/
```

`sek rules install` copies rules only. Rules are selected per project by stack, so they belong to the project. Skills are the same everywhere, so they install once per user.

`sek rules install` makes no network request. A second run with unchanged inputs produces no diff. It refuses to overwrite unmanaged files or locally modified managed files.

### Setup

`sek setup` runs `sek skills install` and then `sek rules install`:

```sh
sek setup
sek setup --agent opencode --stack go
sek setup --team-only
```

It installs the skills once per user and the rules into the current project. The two steps remain separate commands; `setup` is the shortcut.

### Skills

```sh
sek skills install                          # detect agents and link the skills
sek skills install --agent claude-code,opencode
sek skills install --agent all              # all four host directories
sek skills install --copy                   # copy instead of symlink
sek skills list
sek skills reinstall                        # remove what sek installed, then install again
sek skills reinstall --force                # also replace paths sek did not install
sek skills uninstall                        # remove the copy, links, and state
```

The canonical copy is `~/.agents/skills/<skill>/`. A skill folder includes `SKILL.md` and, when it needs them, `workflow.yaml`, `references/`, and `assets/`, so it works without a project import.

Links go into the host directories that exist:

| Agent | Directory |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| OpenCode | `~/.opencode/skills/` |
| Cursor | `~/.cursor/skills/` |

State is in `~/.sek/skills.json`. A second install with the same inputs produces no diff. An existing directory that SEK did not create is refused with exit code 3; pass `--copy` when symlinks are not usable.

`sek skills uninstall` removes the canonical copy, every recorded link, and the state file. It refuses with exit code 3 when a copy or a link was changed by hand, so unmanaged edits are never deleted silently.

`sek skills reinstall` runs the same removal, then installs every skill in the cache again. `--force` also replaces a path at a skill name that SEK did not install, such as a hand-made symlink, and removes locally modified copies.

### Publish to GitHub

Plans stay local under `.sek/planning/<requirement>/` by default. The workflow records the choice as `publish: local` or `publish: github` in `metadata/workflow.yaml`.

To mirror specs and tickets as GitHub issues:

```sh
sek publish github --workspace shared-approval
sek publish github --workspace shared-approval --dry-run
```

- Only `specs/` and `tickets/` are published. The requirement brief, code plan, and consistency report stay local.
- Files remain the source of truth. Re-running updates the issue bodies; edits made on GitHub are overwritten on the next publish.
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

### Exit codes

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | general error, including usage and configuration errors |
| 2 | rules cache missing, run `sek update` |
| 3 | conflict, including malformed `AGENTS.md` markers or an unmanaged file |

### Update the CLI

`sek update` refreshes rules, not the CLI. Upgrade the CLI with `uv tool upgrade sek`, or run the installer again.

### Develop the CLI

```sh
uv sync
uv run pytest
```

The CLI is specified in [`docs/cli-plan.md`](docs/cli-plan.md).

## Precedence

When rules disagree, use this order:

1. Team security rules in [`rules/team/security.md`](rules/team/security.md), unless the team records an explicit security review that approves an exception.
2. A project constraint that the team has agreed on.
3. Other team rules in `rules/team/`, including [`rules/team/ai-engineering-rules.md`](rules/team/ai-engineering-rules.md).
4. Technology rules in `rules/tech/`.

A project constraint cannot override a security rule by itself. If a project needs an exception, stop and get an explicit security review, then record the decision in the project repository. A constraint is not permission to commit a secret, skip authorization, or weaken input validation.

When a project constraint conflicts with a non-security team rule, follow the project constraint and record the conflict in the project repository. If the conflict shows the rule is wrong, open a pull request here.

## Directory structure

```text
sek/
├── AGENTS.md
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── install.sh
├── pyproject.toml
├── src/
│   └── sek/
├── tests/
├── .github/
│   └── workflows/
│       └── rules-lint.yml
├── skills/
│   ├── code-review/
│   │   └── SKILL.md
│   ├── task-definition/
│   │   ├── SKILL.md
│   │   ├── workflow.yaml
│   │   ├── assets/
│   │   └── references/
│   └── verify-log-hygiene/
│       └── SKILL.md
├── benchmark/
│   └── task-definition/
│       ├── README.md
│       ├── cases/
│       ├── principal/
│       └── runner/
├── tools/
│   ├── metrics/
│   │   ├── README.md
│   │   ├── token-count.py
│   │   ├── token-report.md
│   │   ├── token-report.html
│   │   └── token-report.json
│   ├── lint/
│   │   ├── README.md
│   │   └── check_rules.py
│   └── validate-rules/
│       ├── SKILL.md
│       ├── rubric.md
│       ├── task-template.md
│       ├── adversary.md
│       └── grader-prompt.md
├── docs/
│   ├── cli-plan.md
│   ├── agents/
│   │   ├── domain.md
│   │   ├── feature-docs.md
│   │   ├── issue-tracker.md
│   │   └── worktrees.md
│   ├── feature/
│   │   ├── v0.2/
│   │   ├── v0.3/
│   │   └── v0.4/
│   └── verification/          # evaluation reports, created on demand
├── examples/
│   └── task-definition/
│       └── login/
│           └── .sek/planning/login/
├── rules/
│   ├── team/
│   │   ├── ai-engineering-rules.md
│   │   ├── git.md
│   │   ├── code-style.md
│   │   ├── security.md
│   │   └── testing.md
│   └── tech/
│       ├── go/
│       │   ├── architecture.md
│       │   ├── error-handling.md
│       │   └── testing.md
│       ├── flutter/
│       │   ├── architecture.md
│       │   ├── state-management.md
│       │   └── testing.md
│       ├── python/
│       │   ├── architecture.md
│       │   ├── error-handling.md
│       │   └── testing.md
│       ├── react/
│       │   ├── component-design.md
│       │   ├── hooks.md
│       │   └── testing.md
│       └── rust/
│           ├── architecture.md
│           ├── error-handling.md
│           └── testing.md
```

There is no `projects/` directory. Project rules live with the project.

## Stack expectations

Each directory under `rules/tech/` holds the rules for one stack. Before review, at minimum:

- Go: `go build ./...`, `go vet ./...`, and `go test ./...` pass.
- Flutter: `flutter analyze` is clean; widgets do not fetch data; business logic is not in `build`.
- Python: formatting and linting pass; `pytest` passes; no `except` block swallows an error.
- React: typecheck and lint pass; no fetch in render; every `useEffect` has correct dependencies.
- Rust: `cargo fmt --check`, `cargo clippy -- -D warnings`, and `cargo test` pass.

## How an agent uses this repository

1. Read `rules/team/ai-engineering-rules.md`.
2. Read the general team rules.
3. Read `rules/tech/<stack>/` for the stack in use.
4. Read the project's own rules last, because they can override.
5. Apply the rules to the current diff. When a project constraint prevents a rule, say so instead of ignoring it.

Planning is a separate path. When a change needs an approved plan before code, the `task-definition` skill takes over and writes its artifacts under `.sek/planning/`. The rules above still constrain how the work is implemented.

Every rule is a direct instruction ("Do X", "Do not do Y") so the agent can follow it without guessing. A rule that needs human interpretation, organizational context, or a follow-up question is a defect; fix it before merging.

## How to add or change a rule

Read [CONTRIBUTING.md](CONTRIBUTING.md). In short: open a pull request, keep the rule specific, and add an example.

## Contributing

All changes arrive through pull requests. Branch names and commit messages follow [`rules/team/git.md`](rules/team/git.md). Review follows the `code-review` skill in [`skills/code-review/SKILL.md`](skills/code-review/SKILL.md).

## Versions

The repository is released as a whole, not per rule. Releases are Git tags such as `v0.1.0`. See [CHANGELOG.md](CHANGELOG.md) for what changed.

To pin a project to a stable release, read the files at a tag:

```bash
git clone --branch v0.1.0 --depth 1 <repository-url>
```

Do not copy rules from the `main` branch if you need a stable version.

## Open decisions

These are not settled and are marked as recommendations, not rules:

- Documentation language. The repository is written in English to match code and agent tooling.
- License. v0.1.0 uses MIT.
- Branch model and protected branches. `rules/team/git.md` describes common options instead of mandating one.
