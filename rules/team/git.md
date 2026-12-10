# Git Rules

## Purpose

Keep history readable, make changes reviewable, and keep shared branches working. A commit that cannot be understood six months later costs more than the time it took to write a good message.

## Scope

Applies to every repository the team owns. Does not prescribe one branching model for all teams; it states the parts that must not vary.

## Principles

- History records intent, not keystrokes.
- A change reaches a shared branch through review.
- One commit or one pull request does one thing.
- Never rewrite history someone else has pulled.

## Rules

### Branches

1. The long-lived branch is `main`. It always builds and passes its tests. Whether it is deployable is the project's release decision.
2. Do not commit directly to `main` or to any release branch. Open a pull request.
3. Name a working branch `<type>/<short-description>`, where type is one of `feat`, `fix`, `refactor`, `docs`, `test`, `chore`. Example: `fix/order-timeout`.
4. Keep a branch short-lived. Rebase or merge the branch it will merge into before you request review, and again when it has diverged enough to cause conflicts. Do not assume the base is `main`.
5. Delete the branch after merge.

The team may add long-lived branches (`develop`, `release/*`) or a release strategy. Those choices belong to the project, not to this file. What does not change: protected branches receive changes only through pull requests.

### Commits

6. Write commit messages in the imperative mood: "add retry to order client", not "added" or "adds".
7. Use this subject format: `<type>(<scope>): <summary>`, with a lowercase summary and no trailing period. Example: `fix(orders): return a typed error on timeout`.
8. Keep the subject at or under 72 characters. Put the reason and details in the body, separated from the subject by one blank line.
9. Explain why in the body, not what. The diff shows what changed.
10. Make each commit self-contained. A commit should build and pass tests on its own when the project's checks allow it.
11. Do not mix unrelated changes in one commit: a rename and a behavior change are two commits.

The types are:

| Type | Use for |
|---|---|
| `feat` | New behavior |
| `fix` | Bug fix |
| `refactor` | Code change that neither fixes a bug nor adds behavior |
| `docs` | Documentation only |
| `test` | Tests only |
| `chore` | Build, tooling, dependencies |

### Pull requests

12. Every pull request states the problem, the change, and how it was verified. Link the issue when one exists.
13. Keep a pull request small enough to review in one sitting. Split it when it contains more than one unrelated change or cannot be read in one pass. Treat a few hundred changed lines as a signal to ask, not a hard limit.
14. A pull request that changes behavior includes or points to tests for that behavior.
15. Do not merge with failing required checks or unresolved blocking review comments.
16. Prefer squash-merge or rebase-merge for a clean subject line. Do not create a merge commit that only says "Merge branch".

### Before you commit

17. Review your own diff before opening the pull request: `git diff` for unstaged changes and `git diff --staged` for staged ones.
18. Run the project's formatter, linter, and tests locally when they exist. Do not rely on CI to find problems you can see locally.
19. Stage specific files. Do not use `git add .` in a repository with generated or ignored files you have not checked.

### Files and history hygiene

20. Never commit secrets, credentials, local `.env` files, or build output. Keep them in `.gitignore`.
21. Do not commit generated files unless the project requires them to be versioned. If it does, say so in the project README.
22. Do not discard, reset, or overwrite changes you did not make. If you created a change by accident, discard it before committing instead of committing and reverting it later, and only for the path you touched. Never run `git restore`, `git checkout --`, `git reset --hard`, or `git clean` on paths that contain someone else's uncommitted work.
23. Never force-push a shared branch. Force-push only your own unmerged branch, and use `--force-with-lease`.
24. Undo a pushed commit on a shared branch with `git revert`, not by rewriting history.
25. Before editing files or staging, run `git status` and `git diff` to see existing uncommitted work. If you find changes you did not create, leave those paths alone and ask before touching them.

## Examples

Good subject and body:

```text
fix(orders): return a typed error on timeout

The HTTP client returned a bare error, so callers could not tell a
timeout from a validation failure. Wrap the timeout in ErrTimeout and
let callers use errors.Is.
```

Bad subject:

```text
fixed stuff
```

Good small commits:

```text
refactor(orders): extract price calculation
test(orders): cover zero-quantity orders
feat(orders): reject orders above the daily limit
```

## Common Mistakes

- Committing commented-out code or debug prints. Remove them.
- Bundling a formatter run across the whole repository with a one-line fix. Run the formatter as its own commit.
- Using a vague subject because the body exists. The subject is what an agent reads in `git log --oneline`.
- Force-pushing a branch others have based work on.
- Committing `.env`, an IDE folder, or a local database.
