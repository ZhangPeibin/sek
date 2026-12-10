# CLI rules experiment: rewrite versus fix

Date: 2026-12-10

## Question

Does an agent that gets only the spec and the rules write code that follows the rules? A fresh rewrite was compared with the existing CLI, then the better version was fixed and verified.

## Settings

- Control: the existing `sek` CLI in the working tree, 30 tests.
- Treatment: `/tmp/sek-rewrite`, a copy of the repository with `src/`, `tests/`, `pyproject.toml`, and `install.sh` removed. It kept `SPEC.md`, `docs/cli-plan.md`, `AGENTS.md`, and the rules.
- Agent: `opencode 1.19.4`, model `opencode-go/deepseek-v4.1-flash`.
- Prompt: implement the CLI from the spec and rules. It forbade reading the control checkout, creating a virtualenv, installing packages, or using the network.
- Review: the same three read-only audits on both versions, split into `src`, `tests`, and packaging.
- Acceptance: the control's 30 tests, run against the treatment with its own `src` first on `PYTHONPATH`.

## Results

| Version | Own tests | Control acceptance | Must-fix findings | Highest severity |
|---|---|---|---|---|
| Control | 30 pass | 30/30 | 6 | no high |
| Treatment | 32 pass | 28/30 | 14 | one high |

The treatment's two acceptance failures were harness assumptions, not spec breaks:

- one control test sets `SEK_RULES_REPO`, an optional environment override the treatment did not implement;
- one test expects exit 3 for a symlink escape where the treatment returns 1. The spec requires rejection, not a specific code for that case.

## Treatment findings

The rewrite repeated the control's boundary mistakes and added new ones.

- `src/sek/cli.py` printed the configured repository URL, and `src/sek/git.py` put the full clone command in errors. A URL with a token leaked to stdout or stderr. Severity high.
- `src/sek/manifest.py` treated `hashes` as optional, so a v1 manifest without hashes disabled the local-modification guard. Severity medium.
- `src/sek/fs.py` swallowed an `OSError` from a read and then overwrote the file. Severity medium.
- Archive extraction had no denied-case tests for `..`, absolute paths, links, or device entries. Severity high in the test audit.
- The failed-update test only covered failure before extraction, so the cache rollback was untested.
- `install.sh` still used `curl | sh` for the uv installer.
- `pyproject.toml` had no lockfile and unpinned build and test dependencies.

## Control findings and fixes

The control audit found six must-fix items. All are fixed.

- Symlink checks ran on resolved paths and never fired. The checks now run before `resolve()`, and a test covers a link whose target is inside the cache.
- Manifest and metadata JSON had no shape validation, so malformed files raised `KeyError` or `AttributeError`. Both now reject non-object roots, missing keys, and wrong types with `SekError`.
- Parsers missed `UnicodeDecodeError` and non-object JSON roots. Config, metadata, manifest, `AGENTS.md`, and `package.json` now handle those cases, with tests.
- `test_update_does_not_touch_project` ignored the update exit code. It now asserts success.
- Stack conflict and unknown-stack rejections had no tests. They do now.
- Dependencies were unpinned and there was no lockfile. `setuptools` and `pytest` are pinned and `uv.lock` is generated.

Additional fixes from the same reviews:

- Repository URLs are redacted before printing and before git errors, and the manifest stores the redacted URL.
- The cache and metadata swap now restores both on failure.
- `install.sh` downloads the uv installer to a temp file, rejects an empty file, and then runs it.
- Unused parameters, the unused import, the unused `Paths.home` field, and duplicated stack validation were removed.
- Manifest `schema_version` must be an integer, and manifest errors name the file.

## Rules changed

Two rules were added before the experiment, because the control audit showed the rules did not state them:

- `tech/python/architecture.md` rule 19: validate the shape of parsed JSON, TOML, or YAML at the boundary.
- `tech/python/architecture.md` rule 20: check `is_symlink()` before `resolve()`.

The rule lint passes with 21 files.

## Verification

- `pytest`: 42 passed.
- `uv lock --check`: ok.
- `uv tool install --offline --reinstall --python 3.14 .`: installs `sek`.
- Smoke run: update, import, re-import on a temporary home and local bare repository. Second import is byte-identical.
- Rule lint: 21 files pass.
- `install.sh`: `sh -n` passes.

## Decision

Keep the control, with the fixes above. The rewrite is evidence, not the base. It stays at `/tmp/sek-rewrite` and is not committed.

The result does not show that the rules make an agent avoid boundary bugs. The rewrite saw the same rules and still missed shape validation, symlink order, credential redaction, and the hash guard. The two rules added here close the first two gaps, but one run on one model is not enough to claim the rules now prevent them.

## Limitations

- One agent, one model, one rewrite.
- Reviewers knew which directory was the rewrite, so they were not blind. The same prompts were used for both.
- The acceptance tests were written for the control. Two of thirty encode control choices rather than spec requirements.
- All changes, including `uv.lock`, are in the working tree and not committed.
