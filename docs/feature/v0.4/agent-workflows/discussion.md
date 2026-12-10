# Agent-Driven Workflows and Verification - Requirements Discussion

**Status:** analyzing
**Release:** v0.4
**Feature:** agent-workflows

## Problem

This repository gives an agent shared engineering rules. It does not give the agent a process, and it cannot tell whether the agent followed the rules or produced correct work.

Three gaps follow:

1. A project imported with `sek import` has rules but no ordered task procedure. Feature work, bug fixes, and refactors start from whatever the agent decides to do.
2. A completion claim rests on the agent's own statement. There is no persisted evidence that tests, build, or lint actually ran, and no independent review of the diff.
3. The rules improve only through manual edits and the ad hoc A/B harness in `tools/skills/validate-rules/`, which lives outside the project being changed.

The requirement is a system where the shared repository also ships workflow definitions, reusable skills, verification contracts, and run artifacts, so an agent executes a fixed process, records evidence at each stage, and a pull request carries proof that the checks ran.

## Users and Outcomes

Primary user: a developer who uses a coding agent on a project that imported SEK.

Outcomes:

- Before code changes, the agent writes an implementation plan and a verification plan that maps each acceptance criterion to a check.
- The agent implements against the project's rules, then runs the deterministic checks and records command, exit code, and output.
- A review pass produces structured findings. Until finding validation exists, those findings are advisory.
- A pull request cannot merge in enforce mode unless the run evidence exists and the recorded checks reproduce.
- The run ends with a short report that states what passed, what failed, and what remains risky.
- An interrupted run resumes from persisted artifacts instead of conversation history.

## Current Experience

- `team/` holds 6 rule files; `tech/` holds 15 across Go, Rust, Python, Flutter, and React.
- `sek update`, `sek import`, `sek list`, and `sek version` exist in `src/sek/`. Import writes `.sek/rules/`, `.sek/manifest.json`, and a managed block in `AGENTS.md`.
- `docs/cli-plan.md` declares that the CLI must not distribute skills, run agents, or act as a workflow orchestrator. Its non-goals were written for v0.1, not for this feature.
- `.github/workflows/rules-lint.yml` already runs on pull requests, so a merge gate has a host.
- `tools/skills/validate-rules/` is a multi-agent A/B harness for testing the rules. It runs `codex exec` against copied fixtures in `/tmp`. It is not a runtime skill set and produces no per-project artifacts.
- `docs/feature/v0.2/sek-benchmark/discussion.md` scopes the next release to a deterministic rule-quality checker and defers agent-effectiveness measurement.
- No `workflows/`, `skills/`, `verification/`, `adapters/`, or `.sek/runs/` exist.

## Scope

### In Scope

This is the requirement for SEK as an agent-driven knowledge, workflow, skill, and verification system. The proposal's MVP section sets four milestones. They are the delivery sequence, not optional enhancements:

| Milestone | Content | Done when |
|---|---|---|
| M1 Workflow foundation | Workflow format, skill contract, feature workflow, entry skill, planning, verification planning, run artifacts, Codex adapter | One host executes the feature workflow |
| M2 Verification foundation | Verification skill, command runner, verification plan, verification report, finding schema, code review skill, merge gate | Real project checks run, real issues are found, and a pull request carries evidence |
| M3 Workflow quality | Finding verification, fix and re-verification, iteration limits, resume, risk policies | Issues are found, validated, fixed, and rechecked within bounds |
| M4 Benchmark | Historical bug dataset, rule compliance, reviewer recall, false positives, convergence, regression detection | Improvements can be measured |

The system itself covers:

- A versioned workflow definition format with stages, inputs, outputs, and exit criteria.
- One main entry skill per workflow, responsible for ordering, artifact checks, retries, and the final report.
- Reusable skills for planning, verification planning, coding, verification, code review, finding verification, fixing findings, and reporting.
- Persistent run artifacts under `.sek/runs/<run-id>/` covering plan, verification plan, implementation report, verification report, findings, confirmed findings, fix log, and final report.
- Distribution of workflows and skills into the project by `sek import`, next to the rules.
- A deterministic verification runner that executes project-configured commands with timeout, captured output, and exit code.
- Structured findings with severity, file, line, and evidence, validated before they block.
- A merge gate on pull requests with off, observe, and enforce modes.
- One provider adapter, for the agent the team actually uses.
- Resume from `run.json` plus artifacts, with revalidation of stale results.

### Out of Scope

- An LLM runtime, a central orchestrator, or multi-agent scheduling.
- Automatic production deployment.
- Automatic merging of pull requests.
- A web dashboard or hosted service.
- A universal test generator.
- Semantic conflict resolution between rule files.
- Provider-specific behavior inside shared workflow or skill definitions.
- Numeric quality scores for rules or agents (that stays with `sek-benchmark`).
- Replacing the existing rules, CLI commands, or import behavior.

## Required Behaviour

### Artifacts

| Artifact | Content |
|---|---|
| `run.json` | Run id, workflow version, current stage, timestamps, status |
| `workflow.yaml` | Snapshot of the workflow used for this run |
| `task.md` | Requirement as received |
| `task-plan.yaml` | Affected modules, steps, risks, acceptance criteria |
| `verification-plan.yaml` | Each criterion mapped to a check |
| `implementation-report.md` | What changed and why |
| `verification-report.json` | Command, exit code, output, duration per check |
| `findings.json` | Reviewer output |
| `confirmed-findings.json` | Validated findings and their classification |
| `fix-log.md` | Each fix and the evidence it worked |
| `final-report.md` | Status, evidence summary, remaining risk |

Only one file leaves the run directory: `.sek/evidence/<run-id>.json`. The rest of `.sek/runs/<run-id>/` stays out of Git. The evidence file is described under Evidence and Merge Gate.

### Verification Layers

- L1 deterministic: format, lint, type check, unit tests, build.
- L2 behavioral: integration, end-to-end, API, concurrency, property, regression tests.
- L3 AI review: bugs, architecture compliance, security, business logic.
- L4 human review: required for security-critical, payment, infrastructure, CI/CD, and major architecture changes.

### Project Integration

- `sek import` copies the selected workflow definitions and skills into the project, next to the rules. The adapter chooses the skill destination; `AGENTS.md` references only project-relative paths.
- The installed `AGENTS.md` block tells the agent when to use a workflow. The developer keeps asking for work in plain language and does not invoke a command.
- Rules and skills load per stage. Reading every rule and every skill for every task enlarges context and produces worse output.

### Evidence and Merge Gate

A run produces two things a pull request can use: a short report for the developer, and a committed evidence file for the gate.

| Item | Content |
|---|---|
| `.sek/evidence/<run-id>.json` | Run id, base commit, head commit, source diff hash, each acceptance criterion with its command and exit code, overall status |
| `.sek/runs/<run-id>/` | The full artifact set, kept out of Git |

The gate has two layers:

- Local: a pre-commit or pre-push check gives fast feedback. It is bypassable, so it is not authoritative.
- Pull request: a GitHub Actions check validates the evidence. Branch protection makes it required in enforce mode.

Evidence counts only when it is tied to the change:

- The diff hash covers source changes and excludes `.sek/`.
- CI recomputes the diff hash and reruns the recorded commands.
- A token, a label, or a sentence in the PR body is not evidence. Gating on those markers teaches the agent to emit markers.

| Mode | Behavior |
|---|---|
| off | No check. Evidence is optional. |
| observe | The check runs, annotates the pull request, and always reports success. |
| enforce | Missing or invalid evidence, or a failed check, blocks merge. |

New projects default to observe. Promote to enforce after two to four weeks, once the missing-evidence rate and the evidence-does-not-reproduce rate are both low. A non-zero reproduce-failure rate means the process produces fake evidence, and enforcement would only spread it.

Failure handling:

- The check turns red and the pull request stays open.
- The gate never closes a pull request and never merges one. A human merges.
- A team member may add the `sek-waive` label with a reason in the pull request body. The waiver is recorded, not silent.
- Documentation-only changes are exempt by path.

The failure message names the missing command and both ways forward, for example: "Missing evidence for `go test ./...`. Run `sek verify` or add the `sek-waive` label with a reason."

### User Journey

Setup, once per project:

1. The developer installs `sek`, runs `sek update`, then runs `sek import` in the project.
2. Import writes rules, workflows, skills, the `AGENTS.md` block, and the gate configuration in observe mode.

Daily work:

| Step | Who | What happens |
|---|---|---|
| 1 | Developer | States the requirement in the agent chat, in plain language |
| 2 | Agent | Recognizes the SEK instruction in `AGENTS.md`, creates a run, records the requirement |
| 3 | Agent | Produces the implementation plan and the acceptance criteria |
| 4 | Developer | Confirms or corrects the plan when the change is risky; small changes continue without a stop |
| 5 | Agent | Maps each criterion to a check, then implements |
| 6 | Agent | Runs the checks, writes the evidence file, and writes the report |
| 7 | Agent | Reviews the diff and reports advisory findings |
| 8 | Developer | Reads the short report in chat and opens the pull request |
| 9 | CI | Validates the evidence and reruns the recorded commands |
| 10 | Developer | Merges, or adds a waiver with a reason |

The developer's new actions are two: confirm the plan when asked, and read the report. Everything else stays inside the agent.

Resume: the developer says "continue the last sek run". The agent reads `run.json` and the artifacts, revalidates results that may be stale, and continues from the first incomplete stage.

### Gating Rules

- A stage must not start before its required upstream artifacts exist.
- Verification must not report a check as passed without a recorded exit code.
- An advisory review finding never blocks. Only validated findings block, and validation arrives in M3.
- Review and fix stop at a fixed iteration cap, and the run reports failure if blocking findings remain.
- The final report must state failure when a mandatory check fails or a blocking finding is open.
- A run cannot report success when the merge gate would reject its evidence.

## Edge and Failure Cases

- A check times out: recorded as failed with the timeout, not skipped.
- A check command is missing: recorded as failed with the missing command name.
- The agent claims a stage is complete but the artifact is absent or malformed: the workflow stops at that stage.
- The working tree changed since the last artifact was written: prior verification results are stale and must rerun.
- The same finding appears twice: deduplicated, not counted twice.
- A finding is real but predates the change: classified as pre-existing, reported, not blocking.
- A run is resumed after an interrupted fix loop: the iteration count comes from `fix-log.md`, not from memory.
- A run directory already exists: a new run id is allocated instead of overwriting.
- A project has no configured check command: the verification plan must name the gap and the run cannot claim full coverage.
- The evidence names a commit that is not in the pull request: the gate rejects it as stale.
- The evidence was copied from another branch: the diff hash does not match and the gate rejects it.
- New commits arrive after the evidence was written: the gate reruns and the stale evidence fails.
- The waiver label is present without a reason: treated as missing evidence.
- The project has no CI: the gate can run locally only, and enforce mode is unavailable until CI exists.
- A required tool is not installed: the check is recorded as failed with the missing tool, and the gate stays red until it is installed or waived.

## Constraints and Dependencies

- Shared workflows and skills must not name a provider. Provider specifics live in `adapters/`.
- The CLI stays deterministic infrastructure: no model calls, no conversation management, no stage scheduling.
- Verification commands come from project configuration, not from agent output, and run with a timeout.
- Artifacts must not contain secrets; captured output is redacted or truncated with a recorded reason.
- `sek` remains a standard-library Python package. Existing tests must keep passing.
- The workflow format needs a schema and a version, and the schema needs validation before a run starts.
- The requirement's `cmd/sek/` tree and Go implementation note conflict with the shipped Python CLI; the implementation language of the CLI is a separate decision from the language of projects being evaluated.
- Depends on the v0.2 rule-quality work only for the rules it reads, not for code.

Known risks to manage, not reasons to cut the requirement:

- **M1's acceptance criterion depends on M2.** "A complete feature workflow" includes verification, which the milestone table places in M2. The first release therefore ships M1 and M2 together.
- **Stage order has two sources.** `workflow.yaml` and the entry skill can both describe the sequence, and no listed command validates artifacts against the YAML. Give the YAML a consumer, or keep the order in one place.
- **The runner trusts configuration the agent can edit.** The gate mitigates this by rerunning the committed commands in CI and comparing results. The local runner alone does not establish trust.
- **Review independence depends on the host.** A reviewer sharing context with the coder is not independent. Require a separate subagent or CLI invocation, and state that the skill cannot guarantee it alone.
- **Context grows with every rule and skill.** Load only the current stack's rules and the current stage's skill. A workflow that loads everything will produce worse output than no workflow.
- **Rules and skills both change behavior.** A workflow failure can come from the rule text, the skill text, the model, or the runner. Keep the run artifacts detailed enough to tell them apart.

## Decisions

- **This document is a requirement, not a proposal under evaluation.** The user confirmed on 2026-12-10 that the v1.0 write-up is the new requirement. The M1 to M4 milestones are the agreed delivery sequence. The risks above are engineering constraints to design around.
- **Release is v0.4.** The user moved this requirement from v0.3 to v0.4 on 2026-12-10, because the task-definition planning workflow now takes v0.3 and v0.3 was too large with both. Superseded decision: this document previously claimed v0.3 and left v0.2 for the benchmark.
- **The first release is M1 plus M2.** The user chose a verifiable loop over a plan-only cut. The first version runs plan, verification plan, implementation, deterministic checks, code review, report, and merge gate. Review findings are advisory until M3 adds finding verification, because an unvalidated reviewer claim must not block. Rationale: the requirement's own principle says completion needs evidence, and M1 without the M2 runner cannot produce any.
- **Workflows and skills ship into the project.** `sek import` copies them with the rules; the adapter chooses the skill directory and `AGENTS.md` uses project-relative paths. Rationale: a project must work on a machine that never ran `sek update`, and the existing manifest and conflict handling already cover a versioned snapshot.
- **The entry point is an instruction, not a command.** The installed `AGENTS.md` block tells the agent when to run a workflow. Rationale: developers already state requirements in chat; a required command adds a habit that will not form.
- **Human checkpoints are two, with different strength.** Plan confirmation is risk-based. The merge gate is enforced. Rationale: strictness belongs where evidence is cheap to verify, not in the middle of coding.
- **Evidence is bound to the diff.** The evidence file records a source diff hash; CI recomputes it and reruns the commands. Rationale: a gate that accepts a marker teaches the agent to emit markers.
- **The merge gate blocks; it never closes or auto-merges.** A red check leaves the pull request open for a human. The only bypass is the `sek-waive` label with a reason. Rationale: auto-close punishes hotfixes and outside contributors, and auto-merge removes the human decision the gate exists to inform.
- **Gate modes are off, observe, and enforce; new projects start in observe.** Rationale: enforcement before measurement pushes teams to route around the gate.
- **Only one evidence file is committed.** The rest of the run directory stays out of Git and the final report is posted in chat and the pull request. Rationale: eleven committed files per pull request is noise, while the evidence that CI checks must travel with the code.
- **Agent-driven, not engine-driven.** The host agent reads the workflow and executes stages. SEK ships definitions, schemas, and deterministic tools. Rationale: the repo has no runtime and no model access, and every supported host already provides tool calling, file editing, and shell execution.
- **Process lives in the repository, not in a prompt.** Workflow definitions and skills are versioned files under the shared repository, so a rule change and a process change ship through the same review. Rationale: matches how `team/` and `tech/` already work.
- **Artifacts are the state.** Persisted files, not conversation history, define progress. Rationale: a run must survive context loss and a resumed session by another model.
- **Verification is planned before coding.** The plan maps each acceptance criterion to a check, so a missing check is visible before implementation. Rationale: retrofitted tests test what was built, not what was required.
- **Findings need validation.** A reviewer's output is a claim, not a defect. Rationale: the existing `team/code-review.md` already separates blocking from non-blocking, and an unvalidated reviewer will add false positives that cost a fix cycle.

## Open Questions

- **Plan confirmation threshold.** Problem: "risky" is not defined, and every change that stops for confirmation slows the developer. Options: path-based (security, payment, migrations, CI configuration), size-based (files or lines changed), or both. Next step: define in the PRD. Blocks the checkpoint rule, not the gate.
- **Second host.** Problem: the requirement names Codex in M1, and the existing harness already drives `codex exec`; OpenCode runs this session. Options: add OpenCode next for daily use, or wait for demand. Next step: decide after the Codex adapter works. Does not block M1.
- **CLI implementation language.** Problem: the requirement shows `cmd/sek/` and names Go; the shipped CLI is Python under `src/sek/`. Options: keep Python and treat `cmd/sek/` as a drafting artifact, or plan a rewrite. Next step: user confirms. Blocks any CLI change, not the skill content.
- **Verification runner placement.** Problem: `docs/cli-plan.md` forbids a metrics engine and agent orchestration in the CLI, and the benchmark discussion keeps its checker under `tools/`. Options: a new `sek verify` command, or a separate runner under `tools/` that the skill calls. Next step: decide with the M1 cut. Affects packaging.
- **Workflow YAML consumer.** Problem: nothing in the requirement reads `workflow.yaml` except the agent. Options: validate artifacts against it in the CLI, or fold stage order into the entry skill until a validator exists. Next step: decide in technical design.
- **Relationship to v0.2 benchmark.** Problem: the benchmark discussion assumes `v0.2` and defers agent effectiveness; this requirement puts benchmarks at M4. Options: keep both and let M4 supersede the benchmark's phase 2, or merge the two tracks. Next step: user confirms. Does not block M1.

## Evidence

- `README.md` documents `sek update`, `sek import`, `sek list`, and the rules layout; there is no workflow, skill, or run artifact.
- `docs/cli-plan.md` section 4 lists skill distribution, agent execution, and orchestration as v0.1 non-goals; section 15 requires the standard library only.
- `team/code-review.md` already defines blocking and non-blocking findings, which the finding schema can reuse.
- `.github/workflows/rules-lint.yml` runs on pull requests, so the gate can reuse the existing CI host.
- `tools/skills/validate-rules/SKILL.md` is the only existing skill. It validates rules through external agent runs and writes a report to `docs/verification/`.
- `git tag` shows `v0.1.0` as the only release; issue #1 is the v0.1 CLI spec.
- `docs/feature/v0.2/sek-benchmark/discussion.md` claims `v0.2` and defers agent-effectiveness work.
- The source write-up is the SEK v1.0 architecture requirement supplied in the session that opened this discussion. It proposes `team/`, `tech/`, `workflows/`, `skills/`, `verification/`, `adapters/`, `benchmarks/`, and `cmd/sek/`, and defines milestones M1 to M4.
- The user confirmed on 2026-12-10 that the write-up is a new requirement and that the merge gate blocks rather than closes.

## Session Log

### 2026-12-10

The user supplied the SEK v1.0 architecture write-up and confirmed it is a new requirement, not a proposal for review. The repository facts were gathered first: rules and the import CLI exist; no workflow, skill, or verification runtime exists; `v0.2` is claimed by the benchmark discussion. This document now treats the write-up's four components and M1 to M4 milestones as the agreed delivery sequence. My earlier analysis of scope, YAML duplication, runner trust, review independence, and M1 evidence is recorded under Constraints and Dependencies as risks to design around. The release is now `v0.3`, with `v0.2` kept for the benchmark. The first release ships M1 plus M2, with review findings advisory until M3. Skill loading, the second host, and CLI language stay open. Status is `analyzing`.

### 2026-12-10 (release renumbered)

The user split the planning work out of this requirement and takes it as v0.3, because v0.3 carried too much at once. This requirement moves to v0.4 at `docs/feature/v0.4/agent-workflows/`, after the v0.3 task-definition planning workflow and after the v0.2 benchmark. Content and milestones are unchanged. The v0.3 planning artifacts are per-feature, committed, and multi-session; this requirement's planning artifacts stay per-run and out of Git, and a v0.3 Feature becomes this requirement's input at Development Ready.

### 2026-12-10 (continued)

The user confirmed the direction and added a merge gate: a pull request without verification evidence must not merge. Decisions recorded above: workflows and skills are imported into the project; the entry point is an `AGENTS.md` instruction; plan confirmation is risk-based while the merge gate is enforced; evidence is a single committed `.sek/evidence/<run-id>.json` bound to the source diff hash; CI reruns the recorded commands; modes are off, observe, and enforce with observe as the default; a red check blocks merge but never closes the pull request and never merges it; the only bypass is `sek-waive` with a reason, plus a path exemption for documentation-only changes. The user's example gated on session markers such as `/verify`; this document instead requires evidence tied to the diff, because a marker check is satisfied by emitting the marker. The plan confirmation threshold is the remaining product question. Status stays `analyzing`.
