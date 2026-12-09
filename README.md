# Engineering Knowledge

Team-shared engineering rules for people and coding agents.

## What problem this repository solves

Each project used to keep its own copy of "how we review code", "how we wrap Go errors", and "where Flutter state lives". The copies drifted. A developer moving between projects re-learned the same rules. A coding agent had no single source to read.

This repository holds the shared rules in one place. It does not hold project business logic.

## What belongs here

- `team/`: rules that apply to every project, whatever the stack.
- `flutter/`, `go/`, `python/`, `react/`, `rust/`: rules for one technology stack.

Project-specific business rules stay in each project's own repository. The Go CLI, agent skills, and MCP server come in later milestones.

## How to choose the rules you need

| You are | Read |
|---|---|
| Starting or reviewing any project | [`team/`](team/) |
| Writing Go | [`go/`](go/) |
| Writing Flutter | [`flutter/`](flutter/) |
| Writing Python | [`python/`](python/) |
| Writing React | [`react/`](react/) |
| Writing Rust | [`rust/`](rust/) |

Technology rules assume the team rules already apply.

## Precedence

When rules disagree, use this order:

1. Team security rules in [`team/security.md`](team/security.md), unless the team records an explicit security review that approves an exception.
2. A project constraint that the team has agreed on.
3. Other team rules in `team/`.
4. Technology rules in the stack directories.

A project constraint cannot override a security rule by itself. If a project needs an exception, stop and get an explicit security review, then record the decision in the project repository. A constraint is not permission to commit a secret, skip authorization, or weaken input validation.

When a project constraint conflicts with a non-security team rule, follow the project constraint and record the conflict in the project repository. If the conflict shows the rule is wrong, open a pull request here.

## Directory structure

```text
sek/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── team/
│   ├── git.md
│   ├── code-review.md
│   ├── security.md
│   └── testing.md
├── go/
│   ├── architecture.md
│   ├── error-handling.md
│   └── testing.md
├── flutter/
│   ├── architecture.md
│   └── state-management.md
├── python/
│   ├── architecture.md
│   ├── error-handling.md
│   └── testing.md
├── react/
│   ├── component-design.md
│   └── hooks.md
└── rust/
    ├── architecture.md
    ├── error-handling.md
    └── testing.md
```

There is no `projects/` directory. Project rules live with the project.

## Stack expectations

Each stack directory holds the rules. Before review, at minimum:

- Go: `go build ./...`, `go vet ./...`, and `go test ./...` pass.
- Flutter: `flutter analyze` is clean; widgets do not fetch data; business logic is not in `build`.
- Python: formatting and linting pass; `pytest` passes; no `except` block swallows an error.
- React: typecheck and lint pass; no fetch in render; every `useEffect` has correct dependencies.
- Rust: `cargo fmt --check`, `cargo clippy -- -D warnings`, and `cargo test` pass.

## How the pieces fit

```text
Engineering Knowledge Repository
              |
       +------+------+
       |             |
    Team Rules   Technology Rules
       |             |
       +------+------+
              |
       Project Repository
              |
       Project Rules
              |
              v
        Coding Agent
              |
              v
       Software Development
```

The repository currently publishes Markdown only. A later CLI will sync a pinned tag into a project. Skills will wrap these rules for a specific agent. Neither exists yet.

## How to add or change a rule

Read [CONTRIBUTING.md](CONTRIBUTING.md). In short: open a pull request, keep the rule specific, and add an example.

## Contributing

All changes arrive through pull requests. Branch names and commit messages follow [`team/git.md`](team/git.md). Review follows [`team/code-review.md`](team/code-review.md).

## Versions

The repository is released as a whole, not per rule. Releases are Git tags such as `v0.1.0`. See [CHANGELOG.md](CHANGELOG.md) for what changed.

To pin a project to a stable release, read the files at a tag:

```bash
git clone --branch v0.1.0 --depth 1 <repository-url>
```

Do not copy rules from the `main` branch if you need a stable version.

## How coding agents will use this repository

This section explains the planned agent integration to developers. It is not a manual for the agent, and the CLI and skills that load these rules come in a later milestone.

An agent reads only the files it needs:

1. `team/` first.
2. The directory for the stack in use.
3. The project's own rules last, because they can override.

Rules are written as direct instructions ("Do X", "Do not do Y") so an agent can follow them without guessing. When a project constraint prevents a rule, the agent should say so instead of ignoring it.

## Open decisions

These are not settled and are marked as recommendations, not rules:

- Documentation language. v0.1.0 is written in English to match code and agent tooling. Confirm whether the team wants Chinese.
- License. v0.1.0 uses MIT. Confirm this fits company policy.
- Branch model and protected branches. `team/git.md` describes common options instead of mandating one.
