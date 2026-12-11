---
name: code-review
description: Review a pull request with parallel reviewers and validate every finding before reporting it. Use when the user asks for a code review, PR review, bug review, or an assessment of recent changes.
---

# Code Review

Review the pull request the user names. Launch the reviewers below, validate every candidate finding, and report only high-signal issues.

**Agent assumptions (applies to every agent and subagent):**

- All tools work. Do not test a tool or make an exploratory call.
- Only call a tool when it is required to complete the task. Every call needs a stated purpose.
- Every subagent receives the PR title and description, so it knows the author's intent.
- If the host cannot spawn subagents, run the same passes sequentially and say so in the report.

## Models

| Role | Model |
|---|---|
| PR precheck, instruction-file discovery | `opencode-go/deepseek-v4.1-flash#low` |
| Change summary, instruction compliance | `opencode-go/deepseek-v4.1-flash#high` |
| Bug scan, validation of bug findings | `opencode-go/deepseek-v4-pro#high` |
| Validation of instruction violations | `opencode-go/deepseek-v4.1-flash#high` |

If one of these is unavailable, pick the closest available DeepSeek model and say which one you used. Do not fall back to the parent model silently.

## Pipeline

### 1. Precheck

Launch one fast agent to answer whether any of these is true:

- the pull request is closed,
- the pull request is a draft,
- the change does not need review, for example an automated PR or a trivial change that is obviously correct,
- this agent already reviewed it (`gh pr view <PR> --comments`).

If any is true, stop and say which. Still review agent-generated pull requests.

### 2. Find the instruction files

Launch one fast agent to return paths, not contents, for every instruction file that applies:

- the root `AGENTS.md`, plus any `AGENTS.md` in a directory containing a changed file,
- `CLAUDE.md` files in the same positions, when the project uses them.

A file in a sibling directory does not apply to a changed file.

### 3. Summarize the change

Launch one agent to read the pull request and return:

- the changed files and what changed in each,
- the intended behavior from the description,
- anything the description promises that the diff does not do.

### 4. Review in parallel

Launch four agents at the same time. Each returns a list of issues, and each issue carries a description, the file and line, and the reason it was flagged.

**Agents 1 and 2: instruction compliance.** Use the summary model. Split the changed files between them. For each file, consider only instruction files whose path is that file or a parent directory. Quote the exact instruction that is violated.

**Agent 3: bugs in the diff.** Use the bug model. Read the diff only, without extra context. Flag only defects that are visible in the changed lines.

**Agent 4: bugs in the introduced code.** Use the bug model. Look for security issues, wrong logic, and missing error handling, but only inside code this change introduces.

**High signal only.** Flag an issue when:

- the code will fail to compile or parse: syntax error, type error, missing import, unresolved reference,
- the code will definitely produce a wrong result regardless of inputs,
- an instruction is clearly and unambiguously violated, and you can quote it.

Do not flag:

- pre-existing issues the diff did not introduce,
- code that looks wrong but is correct for the inputs the contract allows,
- style or quality concerns,
- potential issues that depend on inputs or state you cannot establish,
- issues a linter will catch,
- general test-coverage, hardening, or security wishes that no instruction requires for this change,
- an instruction the code silences with a documented, scoped ignore,
- subjective suggestions.

If you are not certain an issue is real, do not flag it. A false positive costs more than a missed nit.

### 5. Validate every candidate

For each issue from step 4, launch one agent in parallel:

- bug findings go to the bug model,
- instruction violations go to the compliance model.

The validator gets the PR title, the description, and the issue. It must read the code and answer `confirm` or `refute`. It confirms only when it can point at the exact lines that make the issue real. For an instruction violation, it also confirms that the instruction's path scope covers the file.

### 6. Filter

Drop every issue the validator refuted. What remains is the review.

### 7. Report

List each confirmed issue, most severe first:

- `blocking:` a confirmed bug, a security issue, or a quoted instruction violation,
- `question:` something that depends on intent you cannot confirm,
- `nit:` correct code with a small improvement.

If there are no issues, say: "No issues found. Checked for bugs and instruction compliance."

If the user did not ask for comments on the pull request, stop here.

### 8. Draft the comments

Write out the comments you intend to post, without posting them. One comment per unique issue, never one per occurrence. Check that each one is worth a reviewer's attention.

### 9. Post the comments

Post only when the user asks. Use the host's inline comment tool when it has one, otherwise post one summary comment with `gh pr comment`.

- Include a committable suggestion only when committing it fixes the issue entirely.
- For a larger fix, describe the problem and the direction.
- Link to code with a permalink that uses the full commit SHA and one line of context on each side.

## Notes

- Use the `gh` CLI for GitHub. Do not use web fetch to read a pull request.
- Cite the instruction file and the line for every rule violation.
- Written by an agent or a person, the same standard applies.

## Self-check

- Ran the precheck and skipped a closed, draft, or already-reviewed pull request.
- Read the PR description and the applicable instruction files.
- Every reported issue survived validation.
- No reported issue repeats an existing comment.
- Posting happened only because the user asked.
