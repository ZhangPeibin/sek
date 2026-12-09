# Changelog

All notable changes to this repository are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This repository uses [Semantic Versioning](https://semver.org/). The repository is versioned as a whole; individual rules are not versioned.

## Versioning

| Change | Version bump |
|---|---|
| New rule or new file | Minor, for example `v0.1.0` to `v0.2.0` |
| Correction to wording, example, or link | Patch, for example `v0.1.0` to `v0.1.1` |
| Rule that changes behavior or removes a requirement | Major |
| First stable release | `v1.0.0` |

Every release updates this file and gets a Git tag. The tag name matches the version, for example `v0.1.0`.

## [Unreleased]

### Added

- Python rules: `python/architecture.md`, `python/error-handling.md`, `python/testing.md`.
- Rust rules: `rust/architecture.md`, `rust/error-handling.md`, `rust/testing.md`.

### Changed

- Security rules now outrank project constraints. The root `README.md` requires an explicit security review before a project can override `security.md`.
- `team/git.md` now forbids discarding uncommitted work the agent did not create, requires a worktree check before editing, syncs to the actual base branch, and treats deployability and PR size as project or judgment calls rather than fixed rules.

### Removed

- Directory `README.md` files. The root `README.md` is the single entry point, and its precedence, directory tree, and stack expectations replace the per-directory indexes.

## [v0.1.0] - 2026-12-09

First release of the shared engineering knowledge repository.

### Added

- Root documentation: `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE`.
- Team rules: `team/git.md`, `team/code-review.md`, `team/security.md`.
- Go rules: `go/architecture.md`, `go/error-handling.md`, `go/testing.md`.
- Flutter rules: `flutter/architecture.md`, `flutter/state-management.md`.
- React rules: `react/component-design.md`, `react/hooks.md`.
- A `README.md` in each rule directory.

### Notes

- Rules are written in English.
- The repository is licensed under MIT.
- Later milestones add a CLI, agent skills, and an MCP server. None of these are part of this release.
