# SEK Benchmark - Requirements Discussion

**Status:** analyzing
**Release:** v0.2 (assumed: CLI v0.1 already exists and lists a metrics engine as a non-goal; confirm before a PRD)
**Feature:** sek-benchmark

## Problem

SEK stores shared engineering rules for coding agents, but a rule file does not show whether the rule is executable, whether an agent follows it, or whether loading it improves the result enough to justify the extra tokens and time.

## Users and Outcomes

A rule author runs one command against this repository and gets a repeatable list of structural defects: broken links, missing required sections, catalog scenarios with no rule file, and exact duplicate text. The command does not edit rules and does not score prose with a model.

An agent-effectiveness comparison is a later outcome. It is not part of the first implementation.

## Current Experience

Rules live in `team/` and `tech/`. `CONTRIBUTING.md` already states the file format, required sections, and the quality bar. `sek` imports those files into a project. Nothing in the repo checks the rule files or runs an agent against them. `docs/cli-plan.md` lists a metrics engine and automated rule-quality scoring as non-goals of the CLI.

## Scope

### In Scope

First implementation, called Rule Quality checks:

- Scan `team/` and `tech/` markdown rules.
- Record the git revision of the rules being scanned.
- Check structure that `CONTRIBUTING.md` already requires: kebab-case file name, one `#` heading, required sections present (`Purpose`, `Scope`, `Principles`, `Rules`, `Examples`, `Common Mistakes`), heading levels not skipped, fenced code blocks tagged with a language, relative links that resolve, no empty file.
- Coverage against a hand-maintained scenario catalog. A scenario is covered when the catalog names an existing rule file. A missing file is a finding. The catalog does not claim to cover all of software engineering.
- Testability is a catalog label on each scenario: `deterministic`, `llm`, or `manual`. The report prints the label. A `manual` label is not a defect.
- Exact duplicate paragraphs across rule files are reported as duplication. They are not labeled conflicts.
- Write a JSON report and a short Markdown summary. Findings have severity, file, and evidence.
- Exit non-zero when a critical finding exists. Critical means a required section is missing, a catalog path does not exist, or a link does not resolve.
- Same tree and same catalog produce the same findings.

### Out of Scope

- Putting this command on the `sek` CLI or inside `src/sek/`.
- Numeric dimension scores and a weighted total.
- LLM clarity, consistency, or maintainability judgments.
- Automatic conflict detection. Opposite instructions need a reader; text similarity is not a conflict.
- Editing, deleting, or rewriting rules.
- Agent runs, Rules OFF / ON experiments, adapters, token accounting, hidden tests, and comparison reports.
- A third arm that loads irrelevant rules.
- Support for multiple agents or models.

## Required Behaviour

The first command is:

```sh
uv run python -m sek_benchmark rule-quality
```

Implementation lives under `tools/sek_benchmark/`. The scenario catalog lives under `benchmark/catalog/`. Reports go to `benchmark/reports/` and are not committed as the source of truth; a run can also print to stdout.

The runner only checks files and writes the report. It does not call a model and does not start a coding agent.

## Edge and Failure Cases

- A rule file may omit a section only when `CONTRIBUTING.md` says that section would be empty. The checker still flags a missing `Rules` section, because a rule file with no rules is not executable.
- Duplicate text is a finding at info or warning, not a critical failure.
- A catalog entry whose verification is `llm` or `manual` still passes the file-exists check.
- The command records a timeout or a scanner crash as a failed run. It does not drop findings to force a green report.
- Generated reports must not be treated as a passing grade when a critical finding is present, even if the rest of the tree is clean.

## Constraints and Dependencies

- `sek` stays a standard-library CLI. Benchmark code must not become a dependency of `sek`.
- A change under `tools/` must be exercised by running the checker.
- Rule quality and agent effectiveness stay separate results. The first implementation produces only the rule-quality result.
- Agent-effectiveness oracles, when they exist, come from hidden tests, build, and static checks. The rule text is a label for the case, not the definition of the correct diff.
- Precedence already documented in the repo (project constraint, then team rule, then stack rule) is the conflict policy. The checker does not invent another one.

## Decisions

- **First ship is deterministic rule checks, not the two-benchmark platform.** The platform in the v0.1 write-up needs models, agents, fixtures, and human review before its scores mean anything. The repository can already check structure, links, and a catalog. That check is repeatable on the same commit.
- **No quality score in v0.1.** Counts of findings by severity are the result. A single total would hide a missing rule or a broken link.
- **Conflicts are out of the checker.** Report exact duplication only. Consistency conflicts stay a human review item until a later, explicitly non-gating LLM pass exists.
- **Coverage is the catalog, not the directory listing.** File count is not coverage.
- **Code location is `tools/sek_benchmark/`, catalog and cases under `benchmark/`.** The CLI PRD forbids a metrics engine inside `sek`. The benchmark doc allows the runner to stay out of the rules package.
- **Agent effectiveness starts later, with one case.** The entry case is `go-error-handling-001`: one frozen fixture, hidden tests, one adapter for the agent actually in use, Rules OFF and Rules ON, three repeats, failures kept. Five team cases and five Go cases wait until that harness produces a comparison that can be re-run.
- **LLM evaluators are a review aid, not a gate.** They arrive after the deterministic report is trusted. They must cite a file and a passage. They must not edit rules. Human review accepts or rejects each finding.
- **Irrelevant-rules arm waits.** Add it only after OFF vs ON is stable, to separate relevant rules from extra prompt text.

## Open Questions

- **Release name.** Problem: feature docs require the user to choose the release. Options: keep `v0.2`, or park this under another release. Next step: user confirms. Does not change the scope decision. Blocks the PRD, not the checker design.
- **Phase 2 agent.** Problem: the adapter has to match one real agent. Options: the Cursor agent used in this workspace, or another agent the user names. Next step: choose when phase 1 findings are boring. Does not block the checker.

## Evidence

- `docs/cli-plan.md` non-goals include a metrics engine, automated rule-quality scoring, and running agents.
- `CONTRIBUTING.md` defines the file name, heading, required sections, language-tagged fences, and relative links the checker can enforce.
- `team/` has 6 rule files and `tech/` has 15. No benchmark directory exists.
- `pyproject.toml` publishes only `sek` from `src/`, with no third-party dependencies.
- The source proposal for this feature is the SEK Benchmark v0.1 write-up in the session that opened this discussion. It describes both benchmarks, three evaluator kinds, an agent adapter, and a multi-stage plan. This document keeps that destination and cuts the first implementation to the deterministic rule check.

## Session Log

### 2026-12-10

The user supplied the full SEK Benchmark v0.1 proposal and asked for a decision on how to proceed. The working plan is the deterministic rule checker above. Agent OFF/ON experiments, LLM scoring, and a combined report stay specified but unbuilt. Release `v0.2` is an assumption pending confirmation. Status stays `analyzing` until the user accepts this cut.
