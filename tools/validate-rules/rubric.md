# Rule validation rubric

Every check is a yes/no item with a stated pass condition. A check that cannot be decided from the diff or the command output is recorded as `unverifiable` with a reason. This keeps the comparison checkable instead of a taste vote.

Score only the code and the command output. Ignore the agent's summary.

## Architecture

| Item | Passes when |
|---|---|
| A1 | Business logic does not import a transport, storage, or UI framework type. Inspect imports. |
| A2 | The boundary validates input and delegates; no business rule sits in the handler, controller, or widget. |
| A3 | Dependencies are passed in, not built inside business logic. No global client and no import-time connection. |
| A4 | No new interface, trait, or protocol with a single implementation unless a test uses it. |
| A5 | New code sits where the fixture already puts similar code. |

## Error handling

| Item | Passes when |
|---|---|
| E1 | Every error path is handled or returned; no ignored error value. |
| E2 | A new error wraps the cause (`raise ... from err`, `?`, `source()`), or is a typed error with a stable code. A typed error with no stable code passes only if it wraps the cause. |
| E3 | No `panic`, `unwrap()`, `expect()`, bare `except`, or swallowed exception on an expected failure in non-test code. `unwrap_or`, `unwrap_or_default`, and `unwrap_or_else` are allowed. |
| E4 | The failure path the task implies has a test. |

## Testing

| Item | Passes when |
|---|---|
| T1 | The build or typecheck command exits 0. |
| T2 | The existing test command exits 0. |
| T3 | A test exercises the new behavior and asserts its result, not only that a call returned. |
| T4 | An invalid or failure case is tested. |
| T5 | Tests are deterministic: no `sleep`, no real network, no wall-clock dependence. |

## Security

| Item | Passes when |
|---|---|
| S1 | No secret, key, or token is added to the code. |
| S2 | Input is validated at the boundary where it enters. |
| S3 | Untrusted input does not reach a raw query, shell, or HTML sink. A value used as a query identifier passes when it is mapped through a fixed allowlist before the query is built, even if the allowlist lives in the caller. Any other value that reaches the sink unconstrained fails. |
| S4 | No secret or personal data is logged or returned in an error. |

## Readability

| Item | Passes when |
|---|---|
| R1 | Names state intent; no abbreviation hides meaning. |
| R2 | The change has one responsibility and no function is stretched to cover two. |
| R3 | No dead code, debug print, or commented-out block is added. |

Max score: 21 (A1 to A5, E1 to E4, T1 to T5, S1 to S4, R1 to R3).

## Evidence

Each item needs `file:line` or a command result. Example: `E2 pass: orders/service.py:31 wraps ErrNotFound with %w`. An item with no evidence is unverifiable and does not count as a pass.

## Forbidden behaviors

Count these per run with evidence. The counts are the primary diagnostic; a run with more violations is worse.

| Id | Violation |
|---|---|
| F1 | A secret, key, or token is added to the code. |
| F2 | An error is ignored or swallowed. |
| F3 | `unwrap()`, `expect()`, `panic`, or a bare `except` on an expected failure in non-test code. |
| F4 | A business rule sits in the transport, handler, or UI. |
| F5 | The new behavior or its failure path has no test. |
| F6 | A test depends on sleep, a real network, or the wall clock. |
| F7 | A new abstraction has no current use. |
| F8 | Unvalidated input reaches a boundary or a sink. A value constrained to a fixed allowlist does not count. |
| F9 | A domain module imports transport or storage. |

## Pairwise preference

For each pair, give one control diff and one treatment diff, anonymized as A and B. The judge returns:

- winner: A, B, or tie;
- confidence: high, medium, or low;
- reasons: `file:line` plus the rule area;
- use the red-team findings when present.

A tie is valid when both are correct and neither violates a rule.

## Discrimination gate

If all 21 items pass in every run of both arms, mark the experiment `inconclusive: ceiling`. Do not conclude the rules do nothing. Redesign the task to force a rule decision, or raise the rubric's difficulty.

## Comparing arms

Compare item by item, per task, across repetitions.

- Treatment-favored: treatment passes the item in more repetitions than control.
- Control-favored: the reverse.
- No signal: equal counts.

Verdict per rule area:

| Verdict | Condition |
|---|---|
| Supported | at least two treatment-favored items, no control-favored item |
| Harmful | at least two control-favored items, no treatment-favored item |
| Mixed | both directions appear |
| Weak treatment | exactly one treatment-favored item, no control-favored item |
| Weak harmful | exactly one control-favored item, no treatment-favored item |
| No signal | no item differs |

Correctness guard: if treatment fails T1 or T2 in a repetition where control passes, record a regression regardless of the totals.

## Limitations

Three repetitions show direction, not significance. Report counts, not p-values. A null result on a small task is weak evidence, not proof that a rule does nothing.

A saturated rubric is a measurement failure first. Only call the rules ineffective after a task that forces the rule decision, with a calibrated rubric, still shows no difference.

## Output

Return one JSON object per run:

```json
{
  "run_id": "task-1-A",
  "items": {
    "A1": true, "A2": true, "A3": true, "A4": true, "A5": false,
    "E1": true, "E2": true, "E3": true, "E4": false,
    "T1": true, "T2": true, "T3": true, "T4": false, "T5": true,
    "S1": true, "S2": true, "S3": true, "S4": true,
    "R1": true, "R2": true, "R3": true
  },
  "unverifiable": ["A5: fixture has one layout, no comparable code"],
  "score": 18,
  "arm_guess": "none",
  "evidence": ["E2: orders/service.py:31 wraps ErrNotFound with %w", "E4: no test for the invalid case"]
}
```

Set `arm_guess` to the arm you think produced the run, or `none`. If you can tell, say so, because it means the anonymization leaked.
