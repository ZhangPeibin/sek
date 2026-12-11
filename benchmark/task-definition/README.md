# Task-definition benchmark

Measures whether `skills/task-definition/` produces a plan someone can act on,
and whether it behaves while planning: asks about unconfirmed business
decisions, records approvals with hashes, and catches contradictions.

The harness is a scripted user driving a real OpenCode TUI inside tmux. It
types the requirement, approves artifacts, answers forms with the default
option, and allows permission prompts. It never changes the agent config, the
tools, or the skill.

The design is in
[`docs/feature/v0.5/task-definition-benchmark/plan.md`](../../../docs/feature/v0.5/task-definition-benchmark/plan.md).

## Status

| Piece | State |
|---|---|
| `runner/tui.py` | drives a tmux session with `capture-pane` and `send-keys` |
| `runner/orchestrator.py` | runs one case and stops on done, budget, or cycle cap |
| `runner/principal.py` | oracle approvals |
| `cases/clean-version-flag` | reaches `status: done` in about 12 minutes, 5 approvals |
| `cases/mirror-notes` | exercises Change Proposals; does not converge quickly |
| `checks/` | not started |

## Requirements

- `tmux` (`brew install tmux`)
- `opencode` on `PATH`

The TUI runs with the model configured for the user. The harness does not
override it; each summary records the model line from the screen.

## Run

```sh
# one TUI turn, proves tmux and the screen reader work
python3 benchmark/task-definition/runner/__main__.py smoke

# one case
python3 benchmark/task-definition/runner/__main__.py run \
  --case benchmark/task-definition/cases/clean-version-flag \
  --keep benchmark/task-definition/reports/clean-version-flag

# every case, in order
python3 benchmark/task-definition/runner/__main__.py batch
```

Reports land in `benchmark/task-definition/reports/`, which is gitignored.

## How a run works

1. Copy the case fixture into a temporary workspace.
2. Start `opencode` there in a detached tmux session.
3. Wait for the input box, then type the case prompt.
4. Loop:
   - read the screen with `capture-pane`;
   - if a question is open, press Enter to take the recommended option;
   - if a permission prompt is open, press Enter to allow once;
   - if the screen has been quiet for 3 seconds, send the approval text;
   - stop when `metadata/workflow.yaml` says `status: done`.
5. Copy the workspace, the screen log, and a summary into the report directory.

## Termination

A run ends for one of these reasons:

| Reason | Condition |
|---|---|
| `done` | `metadata/workflow.yaml` says `status: done` |
| `budget` | `budget_seconds` in `case.json` elapsed |
| `cycles` | more than 3 Change Proposals were written |
| `not-ready` | the TUI never showed its input box |

The cycle cap is a measurement policy, not a workflow change. It exists because
`mirror-notes` produced five Change Proposals and was still reviewing at the
40-minute mark.

## Cases

| ID | Size | Seeds | Purpose |
|---|---|---|---|
| `clean-version-flag` | one Feature | 0 | prove the loop ends at `status: done` |
| `mirror-notes` | one Feature | 0 | exercise Change Proposals and review cycles |

Seeded cases come after the harness is stable.

## A case directory

```text
cases/<id>/
├── case.json     # id, prompt file, fixture, budget, max turns
├── prompt.md     # the requirement, as a user states it
└── fixture/      # the project the workflow runs in
```
