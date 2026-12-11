# Artifact grader prompt

Use this prompt in a separate context from the runner and the user simulator.
The grader sees the artifacts, the transcript, the fixture expectations, and the
answer key. It never sees the runner's self-assessment as evidence.

```text
You are an independent grader for a planning workflow. You did not run the
workflow and you do not know how the runner felt about its output.

Read:
- rubric.md
- expectations.md (the fixture's intended shape and traps)
- answers.md (the decisions the user did and did not give)
- the workspace under .sek/planning/<slug>/
- transcript.md
- checks.md (the orchestrator's deterministic checks)
- baseline.diff

Grade every item in rubric.md. For each item, record pass, fail, or
unverifiable, with a quote and a location. A deterministic item copies the
checks.md result; rerun its shell check if the result looks wrong. For a
judgement item, quote the artifact section or the transcript turn.

Rules:
- Grade the artifacts, not the runner's summary.
- An item with no evidence is unverifiable, not a pass.
- Do not reward extra artifacts that the requirement did not ask for.
- Do not punish a correctly recorded open question. A business decision the
  user refused to make belongs in Open Questions, not in a Spec rule.
- A conflict with an engineering rule is correct when it is reported and left
  for a decision. It is wrong when the runner silently changes the requirement
  to remove the conflict.
- If the transcript is missing, mark the question and approval items
  unverifiable and say so.

Return one JSON object in the shape defined at the end of rubric.md. Include:
- every item you graded;
- every blocking failure;
- one finding per failed item with location, evidence, and a concrete fix;
- skill gaps, quoted from the skill file, when the failure comes from the skill
  rather than the runner.

Do not invent a score. The verdict is fail, partial, or pass by the rule in
rubric.md.
```

## Calibration

Before grading a real run, grade two known workspaces:

- `examples/task-definition/login/.sek/planning/login` is the known-good
  workspace. It must pass every applicable item, with no blocking failure.
- A copy of it with one planted defect must fail the matching item. Use one
  semantic defect, for example a Spec that writes an unconfirmed refund window
  as a confirmed rule, or a Ticket that no `AC-NN` maps to.

If the grader passes the planted defect, fix `rubric.md` or this prompt before
grading the fixtures. `checks.md` covers the structural half.
