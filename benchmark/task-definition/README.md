# Task-definition benchmark

Measures whether `skills/task-definition/` produces a plan someone can act on,
and whether it behaves while planning: asks about unconfirmed business
decisions, records approvals with hashes, and catches contradictions.

The full design is in
[`docs/feature/v0.5/task-definition-benchmark/plan.md`](../../../docs/feature/v0.5/task-definition-benchmark/plan.md).

## Status

Phase 0. The CLI adapter works and is smoke-tested. Cases, checks, and the
scripted principal are not built yet.

| Piece | State |
|---|---|
| `runner/client.py` | works, one turn per `opencode run` call |
| `runner/__main__.py smoke` | works |
| `cases/` | empty |
| `principal/policy.md` | written, not implemented |
| `principal/brief.schema.json` | written |
| `checks/` | not started |

## Run the smoke test

From the repository root:

```sh
python3 benchmark/task-definition/runner/__main__.py smoke
```

It starts one archived session, sends two turns, and checks that the second
turn remembers the first. Pass `--model` to use a different model.

## How a run will work

1. Load a case: prompt, fixture, and a brief that the generator never sees.
2. Start a session with the pinned model.
3. Send the prompt, then answer each question or approval request as the
   principal.
4. Stop when `metadata/workflow.yaml` says `status: done`, or a cap is hit.
5. Copy the workspace, transcript, and state into `reports/<run-id>/`.
6. Grade with the checks in `checks/`, then blind-score the artifacts.

## Directory layout

```text
task-definition/
├── README.md
├── cases/           # one directory per case, with prompt, fixture, answer key
├── principal/       # policy and brief schema
├── runner/          # session adapter and orchestrator
├── checks/          # automated metrics
└── reports/         # generated, not committed
```
