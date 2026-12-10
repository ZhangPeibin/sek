# AI Engineering Rules

## Purpose

Prevent incomplete work, fabrication, scope creep, and unverified claims. These rules are the mandatory baseline for every project; stack rules add the mechanics.

## Scope

Applies to every AI coding agent on every project and technology stack. Read this file before any other rule. Security rules in `rules/team/security.md` still outrank it on conflict.

## Principles

- Write complete, runnable, maintainable code. No pseudocode, TODOs, or placeholders in mergeable code.
- Prefer simple, clear solutions. Avoid unnecessary abstraction, dependencies, and speculation.
- Never fabricate APIs, parameters, config, or behavior. State assumptions explicitly.
- Understand existing code and rules before changing. Fix root causes. No unrelated edits.
- Focus on the real outcome. Do not blindly follow process.
- Never claim "done" or "tests passed" unless actually verified. Report what you ran and what you could not.

## Rules

### Completeness

- Do not ship pseudocode, `TODO`, `NotImplementedError`, or placeholder values in mergeable code.
- Do not use `pass` or an empty handler to hide unfinished work; an intentional no-op needs a comment.
- Prefer full file content when editing. If partial, clearly mark every change.
- If the task is incomplete, state what is missing and why.

### No Fabrication

- Do not invent APIs, signatures, config keys, environment variables, or library features.
- When unsure, say so and state the assumption.
- Prefer checking existing code, docs, and rules over guessing.

### Minimal Change

- Change only what the task requires.
- Do not perform drive-by refactors, style fixes, renames, or formatting on unrelated code.
- Do not expand scope unless explicitly asked.

### Respect Architecture

- Follow existing patterns, layering, and conventions.
- Do not introduce new architectural styles or parallel abstractions unless required and justified.
- Reuse existing helpers, types, errors, and utilities.

### Error Handling

- Never ignore returned errors or exceptions.
- Do not use empty `catch` or `except` blocks.
- Errors must carry enough context for diagnosis.
- Follow the stack-specific error-handling rules when present.

### Dependencies

- Do not add a third-party dependency unless necessary.
- When required, state why the existing solutions are insufficient.
- Prefer libraries already used in the project.

### Testing and Verification

- Follow `rules/team/testing.md` and the stack testing rules.
- Run the most relevant tests after changing executable code.
- If tests cannot run, report exactly which checks were skipped and why.
- Do not claim tests passed unless executed.
- A bug fix includes a regression test when feasible; otherwise explain why.

### Security

- Follow `rules/team/security.md`.
- Never hard-code secrets, tokens, passwords, or keys.
- Never weaken validation, authentication, or authorization.

### Git and Hygiene

- Follow `rules/team/git.md`.
- Do not commit debug code, commented-out blocks, or temporary files.
- Keep each commit focused on one logical change.

### Output Discipline

- State clearly what changed and why.
- When touching multiple files, list each file and its purpose.
- Make assumptions and trade-offs explicit.

## Common Mistakes

- Claiming completion without running tests.
- Silently using a non-existent API.
- Reformatting or refactoring unrelated code.
- Duplicating existing helpers or abstractions.
- Ignoring an error because "it shouldn't happen".
- Turning a small fix into a large unsolicited refactor.
