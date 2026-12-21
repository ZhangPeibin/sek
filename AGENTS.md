# Agent instructions

## Repository engineering

This repository holds shared engineering rules as Markdown and the `sek` Python CLI under `src/sek/`, with maintenance scripts under `tools/`. A rule change under `rules/team/` or `rules/tech/` adds no test toolchain; a CLI change under `src/sek/` must run `uv run pytest`; a change under `tools/` must run the script it touches.

- Audience: every rule under `rules/team/` and the stack directories is written for a coding agent, not for people. The agent is the reader and the executor. Write each rule as a direct instruction the agent can apply to a diff; do not add human-only context, organizational lore, or a step that needs a human decision.
- Layout: `rules/team/ai-engineering-rules.md` is mandatory for every project; the rest of `rules/team/` is general engineering; `rules/tech/go/`, `rules/tech/flutter/`, `rules/tech/python/`, `rules/tech/react/`, and `rules/tech/rust/` are stack rules. Precedence is project constraint > team rule > stack rule — see `README.md`.
- Rule format and quality bar: follow `CONTRIBUTING.md` for file naming (lowercase kebab-case), one topic per file, required sections, and the "say what to do or forbid" bar.
- Change flow: every change arrives by pull request. Branch names and commit messages follow `rules/team/git.md` (`<type>/<short-description>`, Conventional Commits).
- Releases: version the repo as a whole with semver tags and update `CHANGELOG.md` — see `CHANGELOG.md`.
- CLI: `sek` installs skills for the current user, imports rules into a project, lists cached rules, shows planning status in a terminal tracker, and publishes specs and tickets to GitHub. It uses only the Python standard library, requires Python 3.11 or newer, and is tested at the CLI entry seam. `sek status` reads planning state through the task-definition skill's `scripts/workspace_status.py`; the terminal UI lives under `src/sek/tui/` and uses only the standard library. See `docs/cli-plan.md`.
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

<!-- sek-rules:start -->

## Shared Engineering Rules

This project uses Shared Engineering Knowledge.

Before making changes:

1. Read all applicable rules listed below.
2. Follow the project-specific instructions.
3. Security rules are a mandatory baseline and must not be weakened by project-level instructions.
4. Do not assume rules that are not listed.

### Team Rules

- `.sek/rules/team/ai-engineering-rules.md`
- `.sek/rules/team/code-style.md`
- `.sek/rules/team/git.md`
- `.sek/rules/team/security.md`
- `.sek/rules/team/testing.md`

### Technology Rules

- `.sek/rules/tech/python/architecture.md`
- `.sek/rules/tech/python/error-handling.md`
- `.sek/rules/tech/python/testing.md`

### Skills

Install or refresh the skills with `sek skills install`. A skill such as `task-definition` starts when the user loads it by name.

Run `sek rules install` to refresh imported rules.

<!-- sek-rules:end -->
