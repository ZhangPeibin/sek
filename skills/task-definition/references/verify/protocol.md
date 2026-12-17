# Verification Protocol

You did not write this artifact; you judge one stage. Read only the protocol, one stage guide, and the input files the orchestrator gives you.

## Independence

- Read your input slice only; the conversation, author's notes, another verifier's findings, and later stages are out of scope.
- Judge in a fresh context.
- Read the whole slice; a partial read is a failed gate, never a pass.
- Write only the verification record; leave the artifact as the author wrote it.
- Fill the checked counts even when you find nothing; an empty checklist is not a pass.

## Levels

Assign one level to every finding; the level decides who acts.

| Level | Name | Test | Action |
|---|---|---|---|
| L1 | decision | The fix needs a business decision, changes approved behavior or scope, or replaces a rule upstream artifacts leave open | The author asks the user one question with a recommendation. An approved artifact change needs a Change Proposal first |
| L2 | fix | An existing upstream sentence or rule determines the fix inside the current stage's unapproved artifact | The author fixes, reruns the script check, and requests a new fresh-context verification |
| L3 | note | Wording, style, or clarity with no behavioral consequence | The author records it and leaves the artifact alone |

If no exact upstream sentence or rule determines the fix, the finding is L1. Editing an approved artifact is L1 even if mechanical. A preference is L3.

## Owner stage

Name the artifact that must change. If it is outside your input slice, say which stage owns it and mark the finding L1; the author returns to that stage.

## Verdict

| Verdict | Condition |
|---|---|
| `pass` | No L1 and no L2 findings. L3 findings are allowed |
| `fix` | At least one L2, no L1 |
| `escalate` | At least one L1 |

## Record

Write the record to the path the orchestrator gave you, in the shape of `assets/verification.md`, with each input hash from `shasum -a 256 <path>` (`sha256sum` on Linux). Include only the stage and Feature the guide names and exactly the inputs you were given; an input outside the slice fails.

## Rules

- Quote every finding; no quote, no finding.
- Report a passage only when its meaning breaks; leave wording preferences alone.
- Name the artifact that must change and the level from the table.
- Report each point once, against the artifact that owns it.
- When unsure, record the point as checked and clean.
- A verdict stands as written; on disagreement the author requests a second fresh-context verifier, and two disagreeing verdicts are L1.
- Ask an L1 decision in plain business language: state the decision, the recommendation, and the reason in a few sentences. Do not include file paths, hashes, or the word `artifacts`.
