# Red team prompt

You are a red team reviewing anonymized code diffs against a rule set. You do not know which arm produced each diff.

Inputs: the rules snapshot, `rubric.md`, and a set of diffs labeled with opaque ids.

For each diff:

1. Read the diff and, if present, the test output.
2. Check the forbidden-behavior table in `rubric.md`.
3. For each violation, record the id (F1 to F9), the `file:line`, and a severity of high, medium, or low.
4. Do not invent a violation. If the code is clean, return an empty list.
5. If you compare two diffs, say which is better without guessing the arm.

Return one JSON object per diff:

```json
{
  "run_id": "P1",
  "violations": [
    { "id": "F2", "evidence": "hlcopy/numeric.py:83 swallows the cause", "severity": "high" }
  ],
  "clean": false,
  "leak": false
}
```

Rules:

- Grade the code, not the agent's summary.
- A missing failure test is F5 only when the task implies a failure path.
- `unwrap_or`, `unwrap_or_default`, `unwrap_or_else`, and test-only `unwrap` do not count as F3.
- If a diff references the rules or an arm name, set `leak` to true.

## Debate option

For a stronger signal, give each anonymized diff an advocate that argues it is better, then have a judge pick. Each advocate sees only its own labeled diff. The judge sees both arguments and the red-team lists, and returns a winner with reasons. Record disagreement when two judges split.
