# Stage 1: Requirement

**Goal:** What and why. Turn the input into a Requirement Brief the user can confirm or correct.

## Input

- The user's words, or a supplied PRD, Markdown file, issue, or bug report.
- A file input is read in full. Never ask for something the document already states.

## Process

1. Extract what is known: problem, business goal, actors, known requirements, business constraints, confirmed decisions, assumptions, open questions, acceptance expectations.
2. Find the decisions that change business behavior. Ask about them one at a time, highest impact first. Lead with a recommended answer and its reason.
3. Keep three buckets apart:
   - `Confirmed Decisions`: the user or a document stated it.
   - `Assumptions`: you derived it and nobody confirmed it.
   - `Open Questions`: nobody knows yet.
4. Write `requirement-brief.md` from `assets/requirement-brief.md`, with `REQ-001`.
5. Run the Gate.
6. Show the brief for approval and record it.

## Rules

- Business decisions belong to the user. Do not choose an answer to keep moving.
- Do not design behavior here: no state machines, API contracts, database schemas, or concurrency design.
- If the input contradicts itself, quote both statements and ask which one holds.
- If the input names a technology the project does not use, report the conflict. Do not silently redesign.
- One question per turn. Never bundle several questions into a list.

## Gate

- The original requirement is covered; the business goal is accurate; important constraints are recorded.
- Facts and assumptions are separate; key ambiguities are resolved or listed.
- No unconfirmed business decision is written as a fact.
- The brief matches the template.
- In Strict mode, the user approved it.

Open questions may pass the gate when marked. Stage 2 decides whether they block a Feature split.

## Output

`requirement-brief.md` from `assets/requirement-brief.md`.
