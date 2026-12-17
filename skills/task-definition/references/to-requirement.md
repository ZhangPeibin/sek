# Requirement

**Goal:** Turn the input into a Requirement Brief the user confirms or corrects.

## Input

- The user's words or a file (PRD, Markdown, issue, bug report). Read it in full; never ask what it states.
- Save the input as `metadata/requirement-source.md`: chat text verbatim, or a copy with its original path. It is verifier input, not an approved artifact.

## Process

1. Extract the input into the brief's sections.
2. Find behavior-changing decisions, including vague terms (`active`, `immediate`, `offline`, `session`, `revoke`). Ask only decisions the source does not answer and that change what gets built. Ask one decision at a time, highest impact first, with a recommendation and reason; when one decision has inseparable details, ask them together instead of a chain of small questions.
3. Keep three buckets apart:
   - `Confirmed Decisions`: the user or a document stated it.
   - `Assumptions`: derived non-behavioral details (naming, layout); never a behavior change.
   - `Open Questions`: nobody knows yet, including behavior-changing unknowns.
4. Write `requirement-brief.md` from `assets/requirement-brief.md`.
5. Run the producing-stage loop in `SKILL.md` for `references/verify/requirement.md`; start one verifier for the whole stage.

## Rules

- Business decisions belong to the user; never choose one to keep moving.
- Record a behavior change in `Confirmed Decisions` only after the user confirms it.
- If the input contradicts itself, quote both statements and ask which holds.
- If the input names a technology the project does not use, report the conflict without redesigning.
- Ask decisions with the question tool in free-text mode; a form fits only a small exhaustive choice, never a numeric value or fact the user may override.
- Keep a question plain and short: state the decision, your recommendation, and the reason in at most three sentences. Do not include file paths, hashes, or the word `artifacts`; put longer context in a short message before the question.

## Output

`metadata/requirement-source.md` and `requirement-brief.md`.
