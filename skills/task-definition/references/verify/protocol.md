# Verification Protocol

You did not write this artifact. You judge one stage.

The orchestrator gives you this protocol, exactly one stage guide from this directory, and the input files for this stage. Read only those files.

## Independence

- Read the files in your input slice. The conversation, the author's notes, another verifier's findings, and later stages are out of scope.
- Judge in a fresh context. If the host cannot provide one, stop; do not claim freshness you do not have.
- Read the whole slice. A partial read is a failed gate, never a pass.
- Write only your verification record; the artifact stays as the author left it.
- Fill the checked counts even when you find nothing. An empty checklist is not a pass.

## Levels

Assign one level to every finding. The level decides who acts.

| Level | Name | Test | Action |
|---|---|---|---|
| L1 | decision | The fix needs a business decision, changes approved behavior or scope, or replaces a rule that upstream artifacts leave open | The author asks the user one question with a recommendation. If an approved artifact must change, a Change Proposal comes first |
| L2 | fix | An existing upstream sentence or rule determines the fix, and the fix stays inside the current stage's unapproved artifact | The author fixes, reruns the script check, and requests a new fresh-context verification |
| L3 | note | Wording, style, or clarity with no behavioral consequence | The author records it and leaves the artifact alone |

If you cannot point to the exact upstream sentence or rule that determines the fix, the finding is L1. If the fix would edit an approved artifact, the finding is L1 even when the edit looks mechanical. A preference is L3.

## Owner stage

Name the artifact that must change. If it is outside your input slice, you cannot judge the fix: say which stage owns it and mark the finding L1. The author returns to that owner stage, not the current one.

## Verdict

| Verdict | Condition |
|---|---|
| `pass` | No L1 and no L2 findings. L3 findings are allowed |
| `fix` | At least one L2, no L1 |
| `escalate` | At least one L1 |

A pass with no checked counts is not a pass.

## Record

Write the record to the path the orchestrator gives you, using `assets/verification.md` as the shape. Compute each input hash with `shasum -a 256 <path>` (`sha256sum` on Linux).

```markdown
# Verification: <stage>

**Stage:** requirement | code-plan | specs | tickets
**Feature:** FNNN, only for specs and tickets
**Verdict:** pass | fix | escalate
**Verifier:** subagent (fresh)

**Inputs:**
- `<path>`: <sha256>

## Checked

- <what you compared and the count>

## Findings

- [L1 | L2 | L3] <claim>. Quote: "<passage from the artifact>"
```

Include only the stage and Feature that the guide names. List exactly the input files you were given. A record that names an input outside its slice fails.

## Rules

- Quote every finding. No quote, no finding.
- Report a passage only when the meaning breaks. Leave wording preferences alone.
- State the artifact that must change and the level from the table.
- Do not report a detail another artifact already states correctly, and do not report the same point under two headings.
- When unsure, record the point as checked and clean. A false finding costs a fix and a new verification.
