# Engineering Knowledge

Team-shared engineering rules for people and coding agents.

## What problem this repository solves

Each project used to keep its own copy of "how we review code", "how we wrap Go errors", and "where Flutter state lives". The copies drifted. A developer moving between projects re-learned the same rules. A coding agent had no single source to read.

This repository holds the shared rules in one place. It does not hold project business logic.

## What belongs here

- `team/`: rules that apply to every project, whatever the stack.
- `flutter/`, `go/`, `react/`: rules for one technology stack.
- Nothing else in Milestone 1.

Project-specific business rules stay in each project's own repository. The Go CLI, agent skills, and MCP server come in later milestones.

## How to choose the rules you need

| You are | Read |
|---|---|
| Starting or reviewing any project | [`team/`](team/README.md) |
| Writing Go | [`go/`](go/README.md) |
| Writing Flutter | [`flutter/`](flutter/README.md) |
| Writing React | [`react/`](react/README.md) |

Technology rules assume the team rules already apply. If a technology rule and a project constraint disagree, the project constraint wins, but open an issue here so the conflict is visible. The one exception is security: a project constraint cannot override [`team/security.md`](team/security.md) without an explicit security review recorded in the project repository.

## Directory structure

```text
engineering-knowledge/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── team/
│   ├── README.md
│   ├── git.md
│   ├── code-review.md
│   ├── security.md
│   └── testing.md
├── go/
│   ├── README.md
│   ├── architecture.md
│   ├── error-handling.md
│   └── testing.md
├── flutter/
│   ├── README.md
│   ├── architecture.md
│   └── state-management.md
└── react/
    ├── README.md
    ├── component-design.md
    └── hooks.md
```

There is no `projects/` directory. Project rules live with the project.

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

Milestone 1 only publishes Markdown. A later CLI will sync a pinned tag into a project. Skills will wrap these rules for a specific agent. Neither exists yet.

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
