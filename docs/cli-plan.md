# SEK CLI v0.1: Product Requirements Document

Status: Draft for implementation
Version: 0.2 (Python)
Product: Shared Engineering Knowledge (SEK)
CLI: `sek`
Implementation language: Python 3.11+
Distribution: `sek-cli` on PyPI. The command is `sek`.

## 1. Overview

SEK is a lightweight, Git-based system for sharing engineering rules across developers, projects, and AI coding agents.

The SEK CLI is installed once on a developer's machine. It downloads and caches the shared rules repository locally, then imports the rules applicable to the current project.

The intended workflow:

```sh
# Install once (see section 6.1 for the other install paths)
curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh

# Refresh the local rules cache
sek update

# Enter any project
cd payment-service

# Import rules into this project
sek rules install
```

After import, the coding agent reads the project's `AGENTS.md` and follows the referenced rule files under `.sek/rules/`.

Product principle:

- `sek update` updates the machine-level knowledge cache.
- `sek rules install` brings a selected snapshot of that knowledge into the current project.
- The coding agent consumes the project-local rules.

The CLI is deterministic infrastructure. It does not make engineering decisions and does not depend on a particular coding agent.

## 2. Problem

Teams often maintain engineering conventions in scattered documents, personal prompts, wiki pages, and code review comments. These conventions are inconsistently applied, especially when developers use different coding agents or work across multiple repositories.

SEK provides:

1. A Git-based source of truth for shared engineering rules.
2. A local cache so developers do not need to fetch rules for every project operation.
3. A repeatable way to select and import rules into a project.
4. A stable agent entry point that works with compatible coding agents.

## 3. Goals

SEK CLI v0.1 must:

1. Be installable once per developer machine.
2. Fetch and update a configured Git-based rules repository.
3. Cache rules locally under `~/.sek/`.
4. Import team-wide rules and selected technology rules into the current project.
5. Support explicit stack selection and team-only imports.
6. Create or safely update an SEK-managed section in `AGENTS.md`.
7. Record the imported source revision and file list in a project manifest.
8. Be safe to run repeatedly (idempotent).
9. Avoid silently overwriting user-authored project instructions.
10. Work independently of Codex, Claude Code, OpenCode, or any other agent.

## 4. Non-goals for v0.1

- Distributing or installing Agent Skills.
- Installing MCP servers or integrating directly with agent APIs.
- Running agents or orchestrating multiple agents.

Note (v0.3): `sek skills install` installs the task-definition skill for the current user. The CLI still does not run agents or orchestrate them.
- Automatically modifying source code to comply with rules.
- A hosted rules registry or SaaS management interface.
- A metrics engine or automated rule-quality scoring.
- Rule authoring UI, approval UI, or web dashboard.
- Automatically updating project imports whenever the local cache changes.
- Replacing the entire `AGENTS.md`.
- Private repository authentication beyond the normal Git credentials available on the machine.
- Complex dependency resolution between rule packs.
- Automatic merging of locally edited imported rule files with upstream changes.

## 5. Users and primary use cases

Primary user: a developer who works across one or more repositories and uses an AI coding agent.

- Use case A, first-time setup: the developer installs `sek`, configures the shared rules repository if needed, and downloads the rules to the local cache.
- Use case B, start using rules in a project: the developer runs `sek rules install`. SEK selects team rules and applicable technology rules, copies them into `.sek/rules/`, writes a manifest, and creates or updates the managed section in `AGENTS.md`.
- Use case C, choose a stack explicitly: `sek rules install --stack go` imports team rules plus Go rules regardless of auto-detection.
- Use case D, refresh a project: after `sek update`, the developer runs `sek rules install` again. SEK replaces the imported snapshot and the managed `AGENTS.md` section without touching content outside it.
- Use case E, inspect available rules: `sek rules list` or `sek rules list --stack go`.
- Use case F, install agent skills: the developer runs `sek skills install` once per machine. It writes the canonical copy under `~/.agents/skills/` and links each detected agent directory.
- Use case G, set up a project in one command: `sek setup` installs the skills once per user, then imports the project's rules.

## 6. User experience and commands

### 6.1 Installation

Python 3.11 or newer is required. The recommended path uses `uv`, which provides its own Python and does not require a system interpreter.

From a checkout:

```sh
uv tool install .
```

A one-line installer is the primary documented path:

```sh
curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
```

For environments that do not allow a pipeline into `sh`, download the script first:

```sh
curl -fLsS https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh -o /tmp/sek-install.sh
sh /tmp/sek-install.sh
```

`install.sh` must:

1. Detect `uv`. If missing, download the official installer to a temp file, reject an empty file, and run it.
2. Remove the older `sek` distribution when it is installed, because it owns the same `sek` executable.
3. Run `uv tool install --upgrade --force --python 3.12` against the configured source.
4. Print the next step, including how to put `uv`'s bin directory on `PATH` when it is missing.
5. Not download rules and not modify any project.

Once the package is published as `sek-cli`, the index paths also work:

```sh
uv tool install sek-cli
pipx install sek-cli
pip install --user sek-cli
```

Development install from a checkout:

```sh
uv sync
uv run sek version
```

The command is always `sek`, the import package is always `sek`, and the `python -m sek` entry point must also work. Installation must not download rules or modify any project.

### 6.2 `sek update`

Purpose: fetch the configured rules repository and refresh the machine-level cache.

```sh
sek update
```

Expected behavior:

1. Load configuration, or use defaults if no configuration exists.
2. Clone the configured repository if the local repository does not exist.
3. If it exists, fetch the configured Git remote.
4. Resolve the configured ref to a concrete commit.
5. Export that revision into the local cache.
6. Validate that the repository has the expected top-level structure.
7. Record the resolved commit and update time in local metadata.
8. Report the source and resolved revision.

`sek update` must not modify the current project's `.sek/` directory or `AGENTS.md`.

Suggested output:

```text
Updating engineering knowledge...
Source: https://github.com/ZhangPeibin/sek.git
Ref: main
Resolved: 8c31f2a
Rules cache updated.
```

Cache behavior:

- Cache root: `~/.sek/cache/`.
- Local configuration and metadata: `~/.sek/config.toml` and `~/.sek/metadata.json`.
- Update must not leave a partially updated cache if fetch, validation, or export fails.
- Refresh into a temporary directory under `~/.sek/` and swap it into place only after validation succeeds.
- Do not delete unrelated files under `~/.sek/`.

Implementation notes:

- Use `subprocess` with the system `git`. Detect it with `shutil.which("git")` and return an actionable error when missing.
- Export with `git archive <commit>` piped to `tar`, or check out into the temporary directory. Do not touch the user's project repository.
- Write metadata atomically with `tempfile` in the same directory plus `os.replace`.

### 6.3 `sek rules install`

Purpose: import rules from the local cache into the current project.

```sh
sek rules install
```

Default behavior:

1. Confirm the current working directory is inside a project directory.
2. Confirm the local rules cache exists. If not, exit with code 2 and explain that `sek update` must be run first.
3. Determine the project's technology stack using conservative detection.
4. Select all applicable team rules and rules for the selected stack or stacks.
5. Copy the selected rules into `.sek/rules/`, preserving the source directory structure.
6. Write or update `.sek/manifest.json`.
7. Create or safely update the SEK-managed section in `AGENTS.md`.
8. Print the selected stacks, imported files, and source revision.

`sek rules install` must not access the network. It operates only on the local cache.

Stack selection flags:

```sh
sek rules install --stack go
sek rules install --stack go,rust
sek rules install --team-only
```

Rules:

- `--stack` explicitly selects one or more technology stacks.
- When `--stack` is supplied, do not also auto-detect stacks.
- `--team-only` imports only `rules/team/` rules.
- `--team-only` and `--stack` are mutually exclusive in v0.1.
- Without either flag, attempt conservative stack detection.
- If no stack is detected, import team rules only and clearly report that no technology stack was detected.
- If multiple stacks are detected, import all confidently detected stacks and report them.
- Never silently guess a stack based on weak evidence.
- Stack identifiers must correspond to available directories under `rules/tech/`.

Initial stack detection. Keep this in one module, `src/sek/detect.py`, so indicators can be added later. Map only to stacks that have a `rules/tech/` directory in this repository.

| Stack | Detection indicator |
|---|---|
| Go | `go.mod` |
| Rust | `Cargo.toml` |
| Python | `pyproject.toml`, `requirements.txt`, or `Pipfile` |
| Flutter | `pubspec.yaml` |
| React | `package.json` with a `react` dependency |

A plain `package.json` with no `react` dependency does not select a stack, because there is no `rules/tech/node` rule directory. Do not infer frameworks or sub-stacks otherwise.

Import destination:

```text
project/
├── AGENTS.md
└── .sek/
    ├── manifest.json
    └── rules/
        ├── team/
        │   ├── ai-engineering-rules.md
        │   ├── security.md
        │   ├── git.md
        │   ├── testing.md
        │   └── code-review.md
        └── tech/
            └── go/
                ├── architecture.md
                ├── error-handling.md
                └── testing.md
```

Only files selected for the current import are copied. Preserve their paths relative to the knowledge repository root.

Optional `--out` flag:

```sh
sek rules install --out .engineering/rules
```

The default `.sek/rules/` path is the required behavior. `--out` may be deferred. If implemented:

- Treat the path as relative to the project root unless it is absolute.
- Reject paths that resolve outside the project root.
- Store the actual rules directory in the manifest.
- Generate `AGENTS.md` references using the same path.
- Do not allow the output path to overwrite `AGENTS.md`, the source knowledge repository, or unrelated project files.

### 6.4 `sek rules list`

Purpose: list rules available in the local cache.

```sh
sek rules list
sek rules list --stack go
```

Behavior:

- `sek rules list` shows team rules and available technology rule groups.
- `sek rules list --stack go` shows team rules and Go rules, or clearly distinguishes the Go-only subset.
- Listing must not modify files.
- If the cache is missing, print the `sek update` instruction and exit with code 2.

Example:

```text
Team rules:
  ai-engineering-rules.md
  security.md
  git.md
  testing.md
  code-review.md

Technology stacks:
  go (3 rules)
  rust (3 rules)
  python (3 rules)
  flutter (2 rules)
  react (2 rules)
```

### 6.5 `sek skills`

Purpose: install the task-definition skill once per user, not per project.

```sh
sek skills install
sek skills install --agent claude-code,opencode
sek skills install --agent all
sek skills install --copy
sek skills list
sek skills uninstall
```

Behavior:

- Canonical copy at `~/.agents/skills/task-definition/`, with `workflow.yaml` beside `SKILL.md`.
- Symlink into the detected agent directories: `~/.claude/skills/`, `~/.codex/skills/`, `~/.config/opencode/skills/`, `~/.cursor/skills/`.
- `--agent` chooses the hosts; `all` creates every host directory. Without it, detect by the existence of the host's home directory.
- `--copy` copies instead of symlinking.
- State is `~/.sek/skills.json`.
- A second install with the same inputs produces no diff.
- An unmanaged destination is a conflict, exit 3.
- A skill whose `SKILL.md` lacks `name` or `description` is rejected, exit 1.
- `sek skills uninstall` removes the canonical copy, every recorded link, and the state file. A changed copy or link is a conflict, exit 3.

### 6.6 `sek publish`

Purpose: mirror specs and tickets to GitHub issues. Files remain the source of truth.

```sh
sek publish github --workspace shared-approval
sek publish github --workspace shared-approval --dry-run
```

Behavior:

- Publishes only `specs/FNNN-*.md` and `tickets/TNNN-*.md`. The requirement brief, code plan, and consistency report stay local.
- One issue per spec or ticket, with labels `sek:spec` and `sek:ticket`.
- The body starts with `<!-- sek:workspace:<slug> -->` and `<!-- sek:artifact:<kind>:<id> -->`, then the source path and the artifact content.
- Issue numbers are stored in `.sek/planning/<slug>/metadata/github.json`.
- A second run updates changed bodies and skips unchanged artifacts. A removed artifact closes its issue with a comment.
- Blocked-by references are rewritten to issue numbers after all tickets exist.
- `--dry-run` prints the planned actions and writes nothing.
- With more than one workspace, `--workspace` is required.
- If the state records a different repository, the command exits 3.
- Requires `gh`, authenticated. All changes go through the GitHub CLI.

### 6.7 `sek setup`

Purpose: set up a project in one command.

```sh
sek setup
sek setup --agent opencode --stack go
sek setup --team-only
```

Behavior:

- Runs `sek skills install` with the given `--agent` and `--copy` flags.
- Then runs `sek rules install` with the given `--stack` and `--team-only` flags.
- Prints both results and the commit once.
- If the skill step fails, the rules step does not run.
- `--stack` with `--team-only` is a usage error, exit 1.

### 6.8 `sek version`

```sh
sek version
```

Print `sek.__version__`. Development builds may print `dev` when no version is injected at build time.

### 6.9 Command parsing and exit codes

Use the standard library `argparse` with subcommands. Keep `main(argv: list[str] | None = None) -> int` so tests can call it directly.

Python's `argparse` exits with code 2 on usage errors. That conflicts with the cache-missing exit code. Subclass `ArgumentParser` and override `error` or `exit` so usage errors exit with code 1. Reserve code 2 for a missing cache and code 3 for conflicts.

## 7. Local configuration and storage

### 7.1 Default paths

```text
~/.sek/
├── config.toml
├── cache/
│   ├── rules/
│   │   ├── team/
│   │   └── tech/
│   └── skills/
├── skills.json
└── metadata.json
```

Keep user configuration separate from downloaded rule content.

### 7.2 Configuration

Default configuration:

```toml
rules_repo = "https://github.com/ZhangPeibin/sek.git"
rules_ref = "main"
```

Requirements:

- Create a default config on first use if needed.
- Parse with `tomllib`, which requires Python 3.11 or newer.
- Allow the repository URL and Git ref to be configured.
- Do not require configuration for the default public repository when a release default is compiled in.
- Configuration errors must identify the invalid key and the expected value.
- Never write credentials or tokens into the config file.
- Use the user's normal Git credential configuration for private repositories.
- Environment-variable overrides are optional. `SEK_RULES_REPO` and `SEK_RULES_REF` override the config values for one run and take precedence over the file.

### 7.3 Git behavior

- Use the configured remote and ref.
- Resolve the ref to a concrete commit SHA with `git rev-parse`.
- Record the resolved SHA, not only the mutable branch name.
- A branch may move between updates; a project import must record the exact cached commit it used.
- Do not run destructive Git operations in a developer's project repository.
- The rules cache is SEK-owned and may be refreshed by SEK.
- Avoid relying on the current branch or working tree of the user's project.
- Use the system `git` through `subprocess` and return an actionable error when it is missing. Do not silently fall back to another source revision.

## 8. Project manifest

SEK writes `.sek/manifest.json` after a successful import.

```json
{
  "schema_version": 1,
  "source": "https://github.com/ZhangPeibin/sek.git",
  "ref": "main",
  "commit": "8c31f2a...",
  "imported_at": "2026-12-09T12:00:00Z",
  "stacks": ["go"],
  "rules_dir": ".sek/rules",
  "rules": [
    "team/ai-engineering-rules.md",
    "team/security.md",
    "team/git.md",
    "team/testing.md",
    "team/code-review.md",
    "tech/go/architecture.md",
    "tech/go/error-handling.md",
    "tech/go/testing.md"
  ]
}
```

Requirements:

- `schema_version` is required for future manifest evolution.
- `source` identifies the rules repository.
- `ref` records the configured ref.
- `commit` records the exact resolved source commit.
- `imported_at` uses UTC RFC 3339 format.
- `stacks` records the selected stacks; use an empty array for team-only imports.
- `rules_dir` records the project-relative destination directory.
- `rules` lists every imported rule relative to the rules repository root.
- Sort arrays deterministically for stable diffs.
- Write the manifest atomically.
- Do not write a successful manifest if copying or updating `AGENTS.md` fails.
- If an existing manifest has an unsupported schema version, stop and explain; do not overwrite it.

The manifest is metadata for SEK and future commands. It is not an agent instruction file.

## 9. AGENTS.md integration

`AGENTS.md` is the agent entry point. It references rule files instead of duplicating their contents.

### 9.1 Managed block

SEK manages only the content between these markers:

```markdown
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
- `.sek/rules/team/security.md`
- `.sek/rules/team/git.md`
- `.sek/rules/team/testing.md`
- `.sek/rules/team/code-review.md`

### Technology Rules

- `.sek/rules/tech/go/architecture.md`
- `.sek/rules/tech/go/error-handling.md`
- `.sek/rules/tech/go/testing.md`

Run `sek rules install` to refresh imported rules.

<!-- sek-rules:end -->
```

The generated list contains only files imported for this project.

### 9.2 Safe update behavior

| Existing state | Required behavior |
|---|---|
| `AGENTS.md` does not exist | Create it with the SEK-managed block. |
| File exists, no SEK markers | Append the managed block, preserving all existing content. |
| Exactly one valid start and end marker | Replace only the content inside the managed block. |
| Only one marker exists | Stop with a conflict error; do not modify the file. |
| Duplicate start or end markers | Stop with a conflict error; do not modify the file. |
| End marker occurs before start marker | Stop with a conflict error; do not modify the file. |

Additional requirements:

- Preserve user-authored content outside the managed block byte-for-byte where practical.
- Do not replace the entire `AGENTS.md`.
- Do not add a second managed block.
- Make repeated imports produce stable output when the source rules and selection have not changed.
- If the managed block is malformed, explain how to repair it manually.
- Do not provide a `--force-agents` option in v0.1.

### 9.3 Rule precedence

The generated block communicates:

1. Team security rules are a mandatory baseline.
2. Other team rules apply across the project.
3. Technology rules apply to code in their relevant stack.
4. Project-specific instructions may add stricter constraints but must not weaken the team security baseline.

SEK does not attempt to resolve semantic conflicts between Markdown rule files in v0.1.

## 10. File safety and import semantics

### 10.1 Ownership

- `~/.sek/cache/` is managed by SEK as its local cache.
- `.sek/rules/` is managed by SEK as imported output.
- `AGENTS.md` is user-owned; SEK owns only its marked block.
- `.sek/manifest.json` is managed by SEK.

### 10.2 Existing imported files

Imported rule files are SEK-managed snapshots.

Before replacing an existing `.sek/rules/` file:

- If the previous manifest identifies it as SEK-managed, it may be updated.
- If a target file exists but is not listed in the previous manifest, do not silently overwrite it; stop with a conflict and explain the path.
- Files previously imported but no longer selected may be removed only if the previous manifest identifies them as SEK-managed.
- Never delete unrelated files under `.sek/`.
- Detect local modifications by comparing against the prior imported hash from the manifest. If a managed file changed locally, fail safely instead of discarding the edit.
- If interactive confirmation is not implemented, fail rather than discard.

### 10.3 Path validation

- Reject absolute paths from rule manifests or repository content.
- Reject paths containing traversal segments such as `..`.
- Ensure resolved source paths remain inside the cached rules repository.
- Ensure resolved destination paths remain inside the project rules directory.
- Use `Path.resolve()` and `is_relative_to()` for the checks.
- Do not follow symlinks that escape the intended source or destination roots.
- Do not execute scripts or commands found in the rules repository.

### 10.4 Atomicity

Where practical:

1. Prepare selected files in a temporary directory under `.sek/`.
2. Validate the prepared output.
3. Prepare the new manifest and `AGENTS.md` content.
4. Commit changes with atomic replacement (`os.replace`).
5. Clean up temporary files.

If a failure occurs before the final replacement, preserve the previous working import.

## 11. Errors and exit codes

| Exit code | Meaning | Example |
|---|---|---|
| `0` | Success | Rules updated or imported successfully. |
| `1` | General error | Git unavailable, network error, invalid config, filesystem error, usage error. |
| `2` | Rules cache missing | Run `sek update` first. |
| `3` | Conflict, user action required | Malformed markers, unmanaged target collision, locally modified managed file. |

Examples:

```text
Error: rules cache not found.
Run `sek update` to download the latest engineering rules.
```

```text
Error: AGENTS.md contains an incomplete SEK managed block.
No files were changed. Repair the markers and run `sek rules install` again.
```

```text
Error: refusing to overwrite an unmanaged file:
.sek/rules/team/security.md
Move the file or resolve the conflict, then retry.
```

Do not print success messages if the operation did not complete.

## 12. Functional requirements summary

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | `sek update` fetches and validates the configured rules source | Must |
| FR-02 | Rules cache is stored under `~/.sek/` | Must |
| FR-03 | `sek rules install` imports from cache without network access | Must |
| FR-04 | Team rules are included by default | Must |
| FR-05 | Technology rules are selected by detection or `--stack` | Must |
| FR-06 | `--team-only` imports only team rules | Must |
| FR-07 | `sek rules list` lists cached rules and stacks | Must |
| FR-08 | `sek version` prints the CLI version | Must |
| FR-09 | `.sek/manifest.json` records source commit and imported files | Must |
| FR-10 | `AGENTS.md` is updated only within SEK markers | Must |
| FR-11 | Malformed or duplicate markers produce a safe conflict | Must |
| FR-12 | Import is idempotent | Must |
| FR-13 | Import validates paths and prevents traversal | Must |
| FR-14 | Import avoids overwriting unmanaged files | Must |
| FR-15 | `--out` supports a safe custom destination | Should; may be deferred |
| FR-16 | Multiple stack detection | Should |
| FR-17 | Detect and warn about locally modified imported files | Must for safe replacement |

## 13. Acceptance criteria

Installation and update:

- [ ] `uv tool install .` from a checkout succeeds, and `sek version` works.
- [ ] `python -m sek version` works.
- [ ] Running `sek update` with a valid source creates or refreshes the local cache.
- [ ] The resolved Git commit is recorded locally.
- [ ] A failed update does not destroy the last known-good cache.
- [ ] Running `update` does not modify the current project.

Import:

- [ ] Running `sek rules install` without a cache exits with code 2 and explains how to update.
- [ ] Running `sek rules install` in a Go project imports team and Go rules.
- [ ] Running `sek rules install --stack rust` imports team and Rust rules even if auto-detection would choose something else.
- [ ] Running `sek rules install --team-only` imports only team rules.
- [ ] Running `sek rules install` does not make network requests.
- [ ] Running import twice with unchanged inputs produces no unnecessary diff.
- [ ] The manifest contains the exact cached source commit and imported file list.
- [ ] The generated `AGENTS.md` block references only imported files.

Safety:

- [ ] Existing `AGENTS.md` content outside the SEK block is preserved.
- [ ] An existing file without markers receives one appended managed block.
- [ ] A valid existing managed block is updated in place.
- [ ] Missing, duplicated, or reversed markers cause a conflict without modifying the file.
- [ ] Unmanaged files in the import destination are not overwritten.
- [ ] Locally modified managed files are not silently discarded.
- [ ] Path traversal and symlink escape attempts are rejected.
- [ ] A failed import does not leave a manifest claiming success.

General:

- [ ] `sek rules list` works from the local cache and does not modify files.
- [ ] `sek version` prints a meaningful version.
- [ ] Errors include a clear next action.
- [ ] Unit and integration tests cover the behaviors above.

## 14. Testing plan

Use pytest with `pythonpath = ["src", "tests"]` and `testpaths = ["tests"]`.

Unit tests:

- Configuration loading, defaults, and invalid values.
- Stack detection for each supported marker.
- Multiple stack detection.
- Rule selection for default, explicit stack, and team-only modes.
- Manifest serialization and deterministic ordering.
- Managed-block parsing and replacement.
- Malformed and duplicate marker detection.
- Path traversal and symlink validation.
- Exit-code mapping, including `argparse` usage errors mapped to code 1.

Integration tests. Use `tmp_path` and a local bare Git repository; tests must not depend on the public network.

1. First update clones a local rules repository.
2. Subsequent update fetches a newer commit.
3. Failed update preserves the prior cache.
4. Import with a Go project selects team and Go rules.
5. Import with explicit Rust stack selects team and Rust rules.
6. Team-only import excludes technology rules.
7. Import without cache returns exit code 2.
8. Import does not contact the network.
9. Existing `AGENTS.md` content is preserved.
10. Re-import updates only the managed block.
11. Malformed markers fail without changing files.
12. Unmanaged destination collisions fail safely.
13. Locally modified imported files are detected.
14. Manifest commit matches the exact cached Git revision.

Manual smoke test:

```sh
# Install from a checkout
uv tool install .

# Update local cache
sek update

# Inspect rules
sek rules list

# Test in a sample Go project
cd /path/to/sample-go-project
sek rules install

# Inspect generated output
cat AGENTS.md
cat .sek/manifest.json
find .sek/rules -type f
```

## 15. Suggested implementation structure

```text
sek/
├── pyproject.toml
├── uv.lock
├── install.sh
├── README.md
├── src/
│   └── sek/
│       ├── __init__.py       # __version__
│       ├── __main__.py       # python -m sek
│       ├── cli.py            # argparse, subcommands, exit-code mapping
│       ├── config.py         # paths, defaults, tomllib
│       ├── git.py            # clone, fetch, ref resolution, archive
│       ├── cache.py          # temporary refresh and swap
│       ├── rules.py          # enumerate, validate, select
│       ├── detect.py         # stack detection
│       ├── manifest.py       # schema and serialization
│       ├── agents.py         # managed-block parsing and generation
│       └── fs.py             # path validation and atomic writes
└── tests/
```

Responsibility boundaries:

- `cli`: command parsing, output, exit codes.
- `config`: paths, defaults, parsing.
- `git`: Git availability, clone, fetch, ref resolution, export.
- `cache`: safe local cache refresh.
- `rules`: enumerate, validate, and select rule files.
- `detect`: project stack detection.
- `manifest`: manifest schema and serialization.
- `agents`: safe managed-block parsing and generation.
- `fs`: path validation and atomic file operations.

Use only the standard library. Do not add `rich`, `click`, or `typer` in v0.1. Do not introduce abstractions for hypothetical future providers.

Recommended `pyproject.toml` values:

```toml
[project]
name = "sek-cli"              # the command stays sek
requires-python = ">=3.11"
dependencies = []

[project.scripts]
sek = "sek.cli:main"

[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[tool.pytest.ini_options]
pythonpath = ["src", "tests"]
testpaths = ["tests"]
```

## 16. Implementation milestones

Milestone 1, CLI skeleton and configuration:

- Create `pyproject.toml`, `src/sek/`, `__init__.py`, `__main__.py`.
- Implement `sek version`.
- Implement configuration paths, defaults, and `tomllib` parsing.
- Implement structured errors and exit-code mapping, including `argparse` usage errors to code 1.
- Done when the CLI installs with `uv tool install .`, `sek version` works, and config tests pass.

Milestone 2, rules source and local cache:

- Implement the Git availability check and subprocess wrapper.
- Implement clone or fetch, ref resolution, and archive export.
- Validate the expected repository layout.
- Implement safe cache refresh and metadata.
- Done when `sek update` works against a local test Git repository and preserves the old cache on failure.

Milestone 3, rule listing and selection:

- Enumerate team and technology rules.
- Implement `sek rules list`.
- Implement stack detection.
- Implement `--stack` and `--team-only`.
- Validate selected rule paths.
- Done when rule selection is deterministic and covered by unit tests.

Milestone 4, project import and manifest:

- Implement project-root handling.
- Copy selected rules to `.sek/rules/`.
- Implement manifest creation and update.
- Detect unmanaged collisions and local modifications.
- Ensure safe replacement and cleanup.
- Done when import creates a correct project snapshot without destroying user files.

Milestone 5, `AGENTS.md` integration:

- Implement managed-block generation.
- Implement safe append and in-place update.
- Handle malformed and duplicate markers.
- Verify idempotency.
- Done when all `AGENTS.md` safety tests pass.

Milestone 6, documentation and release readiness:

- Write README installation and quick-start instructions.
- Document configuration and command flags.
- Document ownership and local modification behavior.
- Run unit, integration, and manual smoke tests.
- Build and publish the wheel, or document the `install.sh` path.
- Done when a developer can install SEK, update the cache, import rules into a project, and use the generated `AGENTS.md` with a coding agent.

## 17. Open decisions and conservative defaults

| Topic | v0.1 default |
|---|---|
| Distribution name | `sek-cli` on PyPI; the command stays `sek` |
| Minimum Python | 3.11 for `tomllib`; `install.sh` installs Python 3.12 through `uv` |
| Install paths | `install.sh`, `uv tool install`, `pipx`, `pip`; document all four |
| Default rules repository | `https://github.com/ZhangPeibin/sek.git`; allow config override |
| Default Git ref | `main` |
| Git implementation | System `git` through `subprocess` |
| Cache strategy | Refresh into a temporary location, validate, then replace |
| No detected stack | Import team rules only and print a clear notice |
| Multiple detected stacks | Import all confidently detected stacks |
| `--out` | Defer if it adds complexity; `.sek/rules/` is mandatory |
| Locally edited imported rules | Detect and fail safely rather than silently overwrite |
| `--force-agents` | Not supported |
| Skills distribution | Out of scope |
| Metrics collection | Out of scope |

## 18. Definition of done

SEK CLI v0.1 is done when a developer can:

1. Install `sek` once with `install.sh` or `uv tool install`.
2. Run `sek update` to refresh the machine-level rules cache.
3. Enter an existing project and run `sek rules install`.
4. See the applicable team and technology rules under `.sek/rules/`.
5. See a valid `.sek/manifest.json` recording the imported snapshot.
6. Open a compatible coding agent and have it discover the rules through `AGENTS.md`.
7. Re-run `sek rules install` safely after the shared rules repository changes.

Keep the implementation small, predictable, and safe. Do not expand v0.1 into a package manager, agent runtime, or workflow orchestrator.
