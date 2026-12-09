# Team Rules

These rules apply to every project, whatever the language or framework.

## Files

| File | Covers |
|---|---|
| [git.md](git.md) | Branches, commits, pull requests, protected branches |
| [code-review.md](code-review.md) | What review checks, how to comment, what blocks a merge |
| [security.md](security.md) | Secrets, input validation, authorization, logging, dependencies |
| [testing.md](testing.md) | Minimum testing expectations across projects and technology stacks |

## Precedence

1. Team security rules in [`security.md`](security.md), unless the team records an explicit security review that approves an exception.
2. A project constraint that the team has agreed on.
3. Other team rules in this directory.
4. Technology rules in `go/`, `flutter/`, `react/`.

A project constraint cannot override a security rule by itself. If a project appears to need an exception, stop and get an explicit security review, then record the decision in the project repository. A constraint is not permission to commit a secret, skip authorization, or weaken input validation.

When a project constraint conflicts with a non-security team rule, follow the project constraint and record the conflict in the project repository. If the conflict shows that the rule is wrong, open a pull request here.

## How to apply these rules

Each file states a requirement and, where useful, an example. Follow the requirement. When a rule does not fit a situation, say why in the pull request or the review instead of ignoring it silently.

Nothing in this directory is a style preference dressed up as policy. If a rule reads like taste, it is a bug in the rule; open an issue.
