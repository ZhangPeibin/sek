# Contributing to Engineering Knowledge

This is a shared repository. Every change arrives through a pull request, and every rule must be actionable by a coding agent that did not write it. The agent is the reader and the executor.

## Where a rule belongs

| Rule type | Location |
|---|---|
| Every project must follow it | `rules/team/` |
| Only one stack must follow it | `rules/tech/go/`, `rules/tech/flutter/`, `rules/tech/python/`, `rules/tech/react/`, or `rules/tech/rust/` |
| One project's business constraint | That project's own repository |
| Instructions for one specific agent | A later agent adapter layer, not here |

When in doubt, ask: "Would a React project and a Go project both have to follow this?" If yes, it is a `rules/team/` rule. If it only makes sense with one language or framework, it is a technology rule.

Do not mix project business rules into team rules. "Orders must be idempotent" is a project rule. "Validate input at the trust boundary" is a team rule.

## Adding a rule

1. Open an issue that states the problem the rule solves. A rule without a concrete failure is a preference.
2. Check for an existing rule that covers it. Extend that rule instead of adding a near-duplicate.
3. Pick the file. Add a new file only when no existing file has the right scope.
4. Write the rule using the format below.
5. Open a pull request. One rule per pull request is easier to review.

## Changing a rule

- Small fixes (typo, broken link, clearer example) go in a patch pull request directly.
- A change to the requirement itself needs a reason in the pull request: what failed under the old rule.
- Removing a rule is a change too. Say why it is no longer true.

## Naming

- File names use lowercase `kebab-case` and end in `.md`: `error-handling.md`, not `ErrorHandling.md`.
- One topic per file. The file name says the topic.
- Do not prefix files with numbers. Order is defined by the root `README.md`, not by file names.

## Markdown format

- One `#` heading per file, matching the file topic.
- Use `##` for sections. Do not skip heading levels.
- Wrap code in fenced blocks with a language tag (`go`, `dart`, `tsx`, `python`, `rust`, `bash`).
- Keep lines readable. Long prose lines are acceptable, but do not hard-wrap inside code.
- Use relative links between files so they work on any branch.

Each rule file uses this structure. Omit a section only when it would be empty.

```markdown
# Rule Title

## Purpose

Why this rule exists. Name the failure it prevents.

## Scope

When it applies and when it does not.

## Principles

The idea behind the rules, in a few sentences.

## Rules

1. A specific requirement.
2. Another specific requirement.

## Examples

Correct and incorrect code.

## Common Mistakes

What agents get wrong.
```

## Quality bar

A rule must tell the agent what to do or what not to do. It must be testable by reading code.

Do not write:

```text
Write clean code.
Follow best practices.
Use good architecture.
```

Write:

```text
Every repository method takes context.Context as its first parameter.
Do not silently ignore a returned error.
Business logic must not depend on HTTP request or response types.
```

Each rule should:

1. Say what is required and what is forbidden.
2. Be executable by an agent: name the action, the artifact, and the check, so the agent applies the rule to a diff without asking a follow-up question.
3. Include a code example when the rule is easier to see than to describe.
4. State its scope, so it is not applied where it does not fit.
5. Avoid contradicting another rule. If two rules interact, link them.
6. Avoid over-constraining. A rule that bans a reasonable choice needs a strong reason.
7. Separate team policy from personal taste. "I prefer early returns" is taste. "Error returns must not be ignored" is policy.

Mark anything not yet agreed with the team as a recommendation, using the word "recommended" or "suggested". Do not present an open question as a rule.

## Avoiding duplicate and conflicting rules

- Before adding a rule, search the repository for the same topic.
- A team rule and a technology rule may both touch a topic. The team rule states the principle; the technology rule says how to apply it in that stack. Link the two and do not repeat the text.
- If two rules conflict, the pull request that resolves the conflict must update both files, not just one.

## Pull request flow

1. Branch from `main`. Use the naming in [`rules/team/git.md`](rules/team/git.md).
2. Make the change.
3. Run the self-check below.
4. Open the pull request with: the problem, the rule added or changed, and the files touched.
5. Get one approval from a maintainer. Changes to more than one technology area need one approval per area when possible.
6. Squash or rebase as the repository requires, then merge.

## Self-check before opening a pull request

- [ ] The rule tells the agent what to do or not do.
- [ ] The agent can apply the rule to a diff without asking a follow-up question.
- [ ] The file name and location match the topic.
- [ ] Links resolve on the branch.
- [ ] Code examples are correct for the stack.
- [ ] No duplicate of an existing rule.
- [ ] No conflict with an existing rule, or the conflict is resolved in the same change.
- [ ] Open questions are marked as recommendations, not rules.


## Developing the CLI

The `sek` CLI lives under `src/sek/` and uses only the Python standard library.

```sh
uv sync
uv run pytest
```

Tests drive the CLI entry point with a temporary home, a temporary project, and a local bare Git repository. Do not add a test that reaches the public network.

## Releasing the CLI

Run the release script from a clean `main` checkout:

```sh
tools/release.sh 0.2.0
```

The script bumps `pyproject.toml` and `src/sek/__init__.py`, moves the `CHANGELOG.md` entries under `## [vX.Y.Z] - <date>`, runs `uv run pytest`, opens and merges a release pull request after checks pass, then tags the merged commit `vX.Y.Z` and pushes the tag. The `release` workflow checks the tag against the package versions, runs the test suite, builds the wheel and sdist with `uv build`, and creates a GitHub Release with those files.

Use `--dry-run` to print the plan, `--no-merge` to stop after opening the pull request, or `--skip-tests` to skip the local test run. Users upgrade with `uv tool upgrade sek-cli`, rerun `install.sh`, or pin a release with `SEK_VERSION=vX.Y.Z`.
