# Task Definition Workflow

Turns a requirement into an approved, traceable development plan: a Requirement Brief, a Code Plan with a Feature DAG, one Spec per Feature, and vertical-slice Tickets, verified by an adversarial consistency review.

The workflow runs inside an existing coding agent. It has no runtime of its own.

## Install

`sek skills install` copies `skills/task-definition/` to
`~/.agents/skills/task-definition/` and places `workflow.yaml` beside
`SKILL.md`. The installed skill is self-contained: the `skill:` paths in
`workflow.yaml` resolve from that directory, and the project supplies only
`.sek/rules/` and `.sek/planning/`.

`sek skills install` links the skill into the agent directories it detects.
Pass `--agent` to choose, or `--copy` when symlinks are not usable.

```text
workflows/task-definition/
├── workflow.yaml                  # stage order, artifacts, modes
└── README.md

skills/task-definition/
├── SKILL.md                       # entry and orchestration
├── assets/                        # artifact templates
└── references/                    # one file per stage, loaded on demand
```

## Status

| Stage | Status |
|---|---|
| Requirement | implemented |
| Code Planning | implemented |
| Spec Definition | implemented |
| Ticket Breakdown | implemented |
| Consistency Check | implemented |

Both Strict and Adaptive modes are implemented.

`examples/task-definition/login/` holds a complete Strict-mode workspace for a login requirement.

## Contract

The authoritative stage contract is `docs/feature/v0.3/task-definition/stage-spec-v2.md`. The consistency review is `docs/feature/v0.3/task-definition/consistency-review-workflow.md`.
