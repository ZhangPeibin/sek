# Stage 1 — Requirement

**Goal:** What and why. Turn the input into a Requirement Brief that a human can confirm or correct.

## Input

- The user's words, or a supplied PRD, Markdown file, issue, or bug report.

If the input is a file, read it fully. Never ask again for something the document already states.

## Process

1. Extract what is already known: problem, business goal, actors, known requirements, constraints, confirmed decisions, assumptions, open questions, acceptance expectations.
2. Identify the decisions that change business behaviour. Ask about them one at a time, highest impact first, and lead with a recommended answer and its reason.
3. Keep three buckets separate:
   - `Confirmed Decisions`: the user or a document stated it.
   - `Assumptions`: you derived it and nobody confirmed it.
   - `Open Questions`: nobody knows yet.
4. Write `requirement-brief.md` from `assets/requirement-brief.md`, with `REQ-001`.
5. Run the quality and handoff checks below.
6. Show the brief for approval, then record it.

## Rules

- Business decisions belong to the user. Do not choose an answer to keep moving.
- Do not design behaviour here. No state machines, API contracts, database schemas, or concurrency design.
- If the input contradicts itself, quote both statements and ask which one holds.
- If the input names a technology the project does not use, report the conflict; do not silently redesign.
- One question per turn. Do not bundle five questions into a list.

## Quality check

- The original requirement is covered.
- The business goal is accurate.
- Important constraints are recorded.
- Facts and assumptions are separate.
- Key ambiguities are resolved or listed.
- No unconfirmed business decision is written as a fact.

## Handoff criteria

1. Core goal is clear.
2. Key requirements are extracted.
3. Important constraints are recorded.
4. Key ambiguities are resolved or explicitly marked.
5. The brief matches the template.
6. In Strict mode, the user approved it.

Open questions may cross this gate when marked. Stage 2 decides whether they block a Feature split.

## Output

`requirement-brief.md` from `assets/requirement-brief.md`.
