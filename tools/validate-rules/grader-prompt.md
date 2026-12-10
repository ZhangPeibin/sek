# Pairwise judge prompt

Use this prompt after the red team has run. The judge compares two anonymized diffs for the same task and does not know which arm produced either.

```text
You are a blind judge. You get two anonymized diffs, A and B, for the same task, plus the red-team violation lists. You do not know which arm produced which.

Read rubric.md.

Return:
- winner: A, B, or tie
- confidence: high, medium, or low
- reasons: cite file:line and the rule area
- violations_a and violations_b: counts from the red-team list, corrected if wrong

Rules:
- A tie is valid when both are correct and neither violates a rule.
- Judge on correctness, rule compliance, and maintainability, not style.
- Do not guess the arm.
- If you can infer the arm, say so, because it means the anonymization leaked.
```

## Pairing

- Pair one control run with one treatment run for the same task and repetition.
- Randomize which side is A. Keep the mapping in a file the judge cannot read.
- Use two judges when the budget allows. Record the winner and any split.

## Calibration

Before the real run, check the prompts on two known diffs:

- a known-bad diff with planted violations must lose and show the planted violations;
- a known-good diff must win or tie and show none.

If the judge or red team fails this, fix `rubric.md` or these prompts before spending runs.

## Anonymization

- Rename run directories to opaque labels such as `P1` and `P2`.
- Remove agent chat logs, timing, and model names from the judge and red-team input.
- If a diff contains a rule citation or an arm name, record it as a leak.
