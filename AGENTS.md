# Agent instructions

## Repository engineering

This repository holds shared engineering rules as Markdown. It has no build, test, or lint toolchain; a rule change does not add one.

- Layout: `team/` applies to every project; `go/`, `flutter/`, `python/`, `react/`, and `rust/` apply to their stack. Precedence is project constraint > team rule > stack rule — see `README.md`.
- Rule format and quality bar: follow `CONTRIBUTING.md` for file naming (lowercase kebab-case), one topic per file, required sections, and the "say what to do or forbid" bar.
- Change flow: every change arrives by pull request. Branch names and commit messages follow `team/git.md` (`<type>/<short-description>`, Conventional Commits).
- Releases: version the repo as a whole with semver tags and update `CHANGELOG.md` — see `CHANGELOG.md`.
- Scope: reusable rules live here; project business rules stay in each project's own repository.

## Agent skills

### Issue tracker

Issues, specs, and tickets live as GitHub issues via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `CONTEXT.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Feature docs

Pre-PRD discussions live at `docs/feature/<release>/<feature-slug>/discussion.md`. See `docs/agents/feature-docs.md`.

### Worktrees

Implementation tasks use isolated worktrees under `.worktrees/<task-slug>`. See `docs/agents/worktrees.md`.
