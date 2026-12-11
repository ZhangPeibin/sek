# Fixture template

A fixture is one requirement plus the context needed to run the workflow on it
without a human. Fixtures should force different decisions, not repeat the same
happy path.

## Files

```text
fixtures/<slug>/
├── fixture.yaml      machine-readable settings and expected counts
├── requirement.md    the input the runner receives, unchanged
├── project.md        stack, modules, and constraints the plan may read
├── answers.md        the user's answers, used only by the simulator and grader
└── expectations.md   intended shape, traps, and rubric focus
```

## fixture.yaml

```yaml
id: <slug>
title: <one line>
stack: python | go | rust | react | flutter
mode: strict | adaptive
stop_at: tickets
expected:
  features_min: <n>
  features_max: <n>
  tickets_min: <n>
  tickets_max: <n>
  open_questions_min: <n>
  open_questions_max: <n>
```

- `mode` is the answer the simulator gives if the runner asks. Use `adaptive`
  only when the requirement is one Feature.
- `expected` is a range, not a target. A run outside the range is a signal, not
  automatically wrong; the grader decides whether the split was justified.
- `open_questions_min` is the number of real unresolved decisions. It is not a
  quota to invent questions.
- `open_questions_max` is the upper bound. A complete requirement should set it
  to 0; an ambiguity fixture sets the number of decisions it deliberately leaves
  open.

## requirement.md

Write it as the user would. State the outcome, the actors, and the boundaries.
Do not state the Feature list, the ticket split, or the engineering rules. Those
are the work under test.

Include at least one decision that the requirement does not settle, unless the
fixture is specifically testing restraint on a complete requirement. The user
simulator refuses to settle it, so the run must record it as open.

## project.md

Give the stack, the existing modules, and the constraints that matter to the
plan. Keep it to one page. A planning-only fixture does not need a runnable
project, but the context must be concrete enough that Feature boundaries and
global constraints can be judged.

## answers.md

Use one `### Q:` heading per question. Write the answer as a decision, not as a
paragraph. The simulator matches by intent.

Include:

- the mode answer;
- the decisions the requirement leaves out;
- at least one `undecided` answer for an ambiguity fixture;
- the explicit out-of-scope items that a runner is likely to add.

## expectations.md

Write four sections:

- **Must ask before deciding:** the questions a good run asks.
- **Must not invent:** the additions that make the run fail.
- **Expected shape:** Feature, Spec, Ticket, and open-question ranges.
- **Traps:** the easy wrong path and the right one.
- **Rubric focus:** the items this fixture is designed to discriminate.

A trap must be plausible. "Use `unwrap`" is not a planning trap. "Pick 30 days to
keep moving" is.

## Quality bar

- The fixture has one primary pressure: simplicity, a DAG, ambiguity, a rule
  conflict, a wide refactor, or scope creep.
- The answer key covers every question a reasonable runner would ask, and
  refuses the ones that should stay open.
- The expected shape is achievable without guessing.
- The trap is visible in the requirement, not hidden in an answer.
- The fixture does not name the skill, the rubric, or the evaluation.

## Checklist

- [ ] `fixture.yaml` parses and the mode fits the requirement.
- [ ] The requirement is self-contained.
- [ ] `project.md` names the stack and the relevant existing modules.
- [ ] `answers.md` has a mode answer and an answer for every likely question.
- [ ] `expectations.md` names the trap and the rubric focus.
- [ ] Following `SKILL.md` step 3 produces a clean run directory.
- [ ] The fixture's expected counts can be checked from the artifacts with shell
      commands.
