# Requirement

**Goal:** What and why. Turn the input into a Requirement Brief the user can confirm or correct.

## Input

- The user's words, or a supplied PRD, Markdown file, issue, or bug report.
- A file input is read in full. Never ask for something the document already states.

At workspace creation, save the input as `metadata/requirement-source.md`:

- Chat input: write the user's text verbatim.
- File input: copy the file and record its original path at the top.

This file is the Requirement verifier's input. It is not an approved plan artifact.

## Process

1. Extract what is known: problem, business goal, actors, known requirements, business constraints, confirmed decisions, assumptions, open questions, acceptance expectations.
2. Find the decisions that change business behavior. Ask about them one at a time, highest impact first. Lead with a recommended answer and its reason.
3. Keep three buckets apart:
   - `Confirmed Decisions`: the user or a document stated it.
   - `Assumptions`: you derived it and nobody confirmed it.
   - `Open Questions`: nobody knows yet.
4. Write `requirement-brief.md` from `assets/requirement-brief.md`, with `REQ-001`.
5. Complete the producing-stage loop in `SKILL.md` with the Requirement gate in `references/verify/requirement.md`. The verifier writes `metadata/verification/requirement.md` from `assets/verification.md`.

## Rules

- Business decisions belong to the user. Do not choose an answer to keep moving.
- Do not design behavior here: no state machines, API contracts, database schemas, or concurrency design.
- If the input contradicts itself, quote both statements and ask which one holds.
- If the input names a technology the project does not use, report the conflict. Do not silently redesign.
- One question per turn. Never bundle several questions into a list.
- An inference is never a confirmed decision.
- Ask for approval only after the verification passes.

## Gate

- `scripts/check_plan.py --stage requirement` passes.
- `metadata/verification/requirement.md` has `verdict: pass` and matching input hashes.
- The original requirement is covered; the business goal is accurate; important constraints are recorded.
- Facts and assumptions are separate; key ambiguities are resolved or listed.
- No unconfirmed business decision is written as a fact.
- The user approved the brief.

## Output

- `metadata/requirement-source.md` with the supplied input.
- `requirement-brief.md` from `assets/requirement-brief.md`.
