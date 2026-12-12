# Plan: agent interaction kit

**Status:** Implemented. The harness lives in `benchmark/kit/`; the
task-definition benchmark supplies `bench.py`, its cases, and its grader.

## Goal

One shared kit that starts an agent, drives its terminal UI like a person, and
returns each turn as a structured result. A benchmark supplies only its cases,
its policy, and its grading.

Non-goals:

- Running a skill non-interactively. When the workflow has no gate, call
  `opencode run` and skip this kit.
- Grading. `checks/grade.py` stays with each benchmark.
- Multiple agent hosts in this change. The host profile is the seam; only
  OpenCode ships.
- An HTTP or API backend. The session class is the seam; only tmux ships.

## Layers

```text
benchmark/<name>/
    cases/, checks/, policy    how to test this skill
benchmark/kit/
    session.py   tmux: start, capture, send keys, wait for quiet
    host.py      screen markers and the launch command for one agent
    turn.py      Turn and Action, the data the policy sees
    case.py      case.json loading
    runner.py    the drive loop: budget, done check, apply actions, record
    recorder.py  screen.log, summary.json, workspace snapshot
```

`runner.py` knows nothing about `workflow.yaml`, `# Questions`, or Change
Proposals. Those stay in the benchmark's policy.

## API

```python
# host.py
@dataclass(frozen=True)
class Host:
    command: str
    ready: str       # input box is up
    form: str        # a form waits for the default key
    permission: str  # a permission prompt is open
    interrupt: str   # the agent is still working
    model: str       # the status line that names the model

OPENCODE = Host(
    command="opencode",
    ready="ctrl+p commands",
    form="enter submit",
    permission="Permission required",
    interrupt="esc interrupt",
    model="Build ·",
)
```

```python
# session.py
class Session:
    def __init__(self, cwd: Path, host: Host = OPENCODE): ...
    def ready(self, timeout: float = 60) -> bool: ...
    def capture(self) -> str: ...
    def send_text(self, text: str) -> None: ...
    def send_key(self, key: str) -> None: ...
    def wait_stable(self, quiet: float = 3, timeout: float = 180) -> str: ...
    def model_line(self) -> str: ...
    def close(self) -> None: ...

def smoke(host: Host = OPENCODE) -> tuple[bool, str]: ...
```

```python
# turn.py
@dataclass(frozen=True)
class Turn:
    screen: str          # normalized screen, trailing spaces removed
    state: str           # "reply", "form", or "permission"
    interrupted: bool    # the interrupt hint is on screen
    changed: bool        # differs from the previous capture
    quiet_for: float     # seconds since the screen last changed
    elapsed: float       # seconds since the run started

@dataclass(frozen=True)
class Action:
    kind: str            # "text" or "key"
    value: str
    note: str = ""       # written to screen.log, e.g. "question"
```

```python
# runner.py
class Bench(Protocol):
    def done(self, workspace: Path) -> str | None: ...
    def act(self, turn: Turn) -> Action | None: ...
    def summary(self, counts: Counts) -> dict[str, object]: ...

def run(case: Case, bench: Bench, *, keep: Path | None = None) -> Outcome: ...
```

`done()` returns a reason (`done`, `cycles`) or `None`. `act()` returns the next
action, or `None` to keep polling. Any cooldown or retry limit belongs to the
policy, because only the policy knows what a repeated question means. `Counts`
reports how many text and key actions the loop applied, so the policy can map
them to its own summary fields.

## Task-definition side

```text
benchmark/task-definition/
    bench.py            TaskDefinitionBench: done, question handling, approval
    runner/__main__.py  thin CLI: smoke, run, batch
    checks/grade.py     unchanged
```

`TaskDefinitionBench.act` reproduces today's order:

1. A `# Questions` block with the interrupt hint: press Enter after 3 seconds,
   at most twice, and never fall through to approval while it is visible.
2. A permission prompt: press Enter once the cooldown has passed.
3. A form: press Enter once the cooldown has passed.
4. A quiet screen: send the approval text and count it.

`done` checks `metadata/workflow.yaml` for `status: done`, then the Change
Proposal cap.

## Migration

1. Add `benchmark/kit/` with the modules above. Move `runner/tui.py` into
   `kit/session.py`, and the screen markers into `kit/host.py`.
2. Move the generic half of `runner/orchestrator.py` into `kit/runner.py`.
3. Add `benchmark/task-definition/bench.py` with the task-specific half, and
   reduce `runner/__main__.py` to argument parsing.
4. Delete `runner/tui.py`, `runner/orchestrator.py`, and `runner/principal.py`.
5. Keep the CLI flags, report layout, and `screen.log` format unchanged so
   existing reports and the grader still work.
6. Update the benchmark README's status table and run instructions.
7. Add a changelog entry.

## Testing

- `python3 benchmark/task-definition/runner/__main__.py smoke` must pass. It
  proves the tmux driver, the host markers, and the screen reader still work.
- Import check: `python3 -c "import kit.runner"` from `benchmark/`.
- Run `clean-version-flag` with `--keep` and compare its outcome with the
  existing report: same reason, roughly the same approvals, a valid
  `screen.log` and `summary.json`. This costs about twelve minutes and real
  tokens, so run it only after the smoke test passes.
- Re-run `checks/grade.py` on the new report to confirm the log format still
  feeds the recall check.

## Risks

| Risk | Mitigation |
|---|---|
| The refactor changes timing and the run stops converging | Keep the loop order and cooldowns identical; compare one full run against the last report. |
| Host markers drift with an OpenCode release | All markers live in `host.py`; one file to update. |
| Kit grows benchmark-specific knowledge | The protocol only exposes `Turn`, `Action`, and `done`; anything that names an artifact stays in the benchmark. |
| Two benchmarks need different loops | `Session` stays usable without `runner.run`; a benchmark can write its own loop. |
| `max_turns` in `case.json` is declared but never enforced today | Keep the current behavior in this change; decide separately whether to enforce it. |

## Open questions

- Does a second benchmark arrive soon enough to validate the policy interface?
  If not, keep `Bench` minimal and adjust after the second consumer exists.
- Should the kit expose a `batch` helper, or does each benchmark keep its own
  case directory layout? For now the CLI keeps `batch`.
