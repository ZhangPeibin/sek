# Task Definition Workflow - Requirements Discussion

**Status:** ready-for-prd
**Release:** v0.3
**Feature:** task-definition

## Problem

A coding agent receives requirements as chat prose, a PRD, a Markdown file, or an issue. None of those inputs is a reliable development task:

- The requirement is incomplete or ambiguous, and the agent fills the gap with invented business rules.
- A PRD states business goals but leaves out technical boundaries and acceptance detail.
- A large requirement contains several independent features, but it arrives as one undifferentiated block.
- Features have no per-feature behaviour contract, so there is nothing to check the work against.
- Work is not decomposed into units an agent can execute, and the order between those units is implicit.
- Nothing ties a completed task back to the requirement that justified it.

Today an agent can start coding without understanding the requirement, and no artifact records what was asked, what was decided, or what "done" means.

The requirement is a Task Definition Workflow that turns any requirement input into a structured, traceable, approved Code Plan, a set of Feature Specs, and a set of Tickets.

## Users and Outcomes

Primary user: a developer or product owner who hands requirement material to a coding agent.

Outcomes:

- The agent asks about the decisions that change behaviour instead of guessing them, and records each confirmed answer.
- The requirement becomes one Code Plan with a Feature list and an implementation order.
- Each Feature gets exactly one Spec that states behaviour, scope, business rules, and acceptance criteria.
- Each Spec is decomposed into independently executable Tickets with explicit dependencies.
- Every acceptance criterion traces back to the original requirement through plan, spec, and ticket.
- Nothing is marked ready for development until a human approves it, and an approved artifact cannot be changed silently.
- The handoff artifact is small enough for a coding agent to pick up one Ticket without rereading everything.

## Current Experience

- `team/` holds 6 rule files and `tech/` holds 15. The agent reads rules; it has no ordered task process for requirement analysis.
- `sek update`, `sek import`, `sek list`, and `sek version` exist in `src/sek/`. Import writes `.sek/rules/`, `.sek/manifest.json`, and a managed `AGENTS.md` block.
- `docs/cli-plan.md` lists skill distribution, agent execution, and workflow orchestration as v0.1 non-goals. Section 15 requires the standard library only.
- `docs/feature/v0.4/agent-workflows/discussion.md` already defines a planning stage inside a per-run workflow: `task.md`, `task-plan.yaml`, and `verification-plan.yaml` live under `.sek/runs/<run-id>/`, are excluded from Git, and are scoped to one change. It ships after this requirement.
- `docs/agents/feature-docs.md` and `docs/agents/issue-tracker.md` place pre-PRD discussion under `docs/feature/` and formal PRDs and tickets in GitHub issues.
- The local skill set already contains `requirements-analysis` (discussion record), `to-spec` (PRD), and `to-tickets` (ticket decomposition). The proposed workflow restates that pipeline; its new content is durable in-project artifacts, cross-artifact traceability, consistency checks, and approval state.
- No `workflows/`, `skills/`, `.sek/planning/`, or approval-state mechanism exists in the repository.

## Scope

### In Scope

From the source write-up's MVP section:

- Natural-language requirement input and PRD / Markdown requirement input.
- Requirement understanding and requirement clarification, with confirmed decisions recorded.
- Code Plan generation with Feature list, Feature dependencies, order, technical direction, global constraints, and open questions.
- Feature decomposition.
- One Feature = one Spec.
- One Spec = N Tickets.
- Ticket dependencies, including cycle detection.
- TDD-oriented guidance per Ticket, without a fixed template.
- A basic consistency check across requirement, plan, spec, and tickets, reported as specific findings with evidence.
- Human approval before Development Ready.
- Markdown artifacts on disk.

The workflow states are `Draft`, `Understanding`, `Clarification`, `Requirement Confirmed`, `Planning`, `Spec Generated`, `Tickets Generated`, `Review`, `Approved`, `Development Ready`.

### Out of Scope

- Writing code, opening pull requests, running CI/CD, deploying.
- A full code review system.
- Benchmark and rule-quality evaluation.
- Multi-agent parallel execution and scheduling.
- A project management platform or a full issue tracker.
- Silently changing an approved Spec.
- Replacing Jira, Linear, or GitHub Issues.

## Required Behaviour

### Artifacts

The source write-up proposes this tree. The exact layout is a technical decision.

```text
project/.sek/planning/<feature>/
    requirement.md
    code-plan.md
    features/F001-<slug>/spec.md
    features/F001-<slug>/tickets/T001-<slug>.md
    metadata/status.yaml
    metadata/dependencies.yaml
```

| Artifact | Responsibility |
|---|---|
| `requirement.md` | Original requirement, structured summary, and confirmed decisions |
| `code-plan.md` | Overall goal, context, technical direction, Feature list, Feature dependencies, order, global constraints, open questions |
| `spec.md` | Behaviour contract for one Feature: scope, out of scope, user stories, functional requirements, business rules, data, interface, errors, acceptance criteria, dependencies, constraints, open questions |
| `tickets/TNNN-*.md` | One executable unit: objective, context, scope, out of scope, requirements, dependencies, implementation guidance, acceptance criteria, completion criteria |
| `status.yaml` | Current workflow state and approval records |
| `dependencies.yaml` | Feature and Ticket dependency graph |

An approved Spec is immutable in place. A change requires a Change Proposal that names the reason, the affected Features, Specs, Tickets, and the effect on order, and the user must confirm it before any artifact changes.

### Clarification

- Ask about the decisions that change business behaviour first.
- Do not ask again for information already given in a document.
- Separate what the user confirmed, what the agent inferred, and what is still open. An inference is never recorded as a confirmed fact.
- Record rejected options when the reason explains a boundary.

### Decomposition

- Split Features by business capability and functional boundary, not by file, table, or technical layer.
- A simple requirement may have one Feature. A complex one must not become one giant Feature.
- Each Feature has independent acceptance value and low coupling to the others.
- A Ticket references its parent Spec instead of copying it.
- A Ticket stays inside its parent Spec's scope.
- Every important Spec requirement maps to a Ticket or a recorded decision that it is handled elsewhere.
- A Ticket that cannot be finished in one bounded agent session is too large; splitting purely to hit a size target is not a goal.

### TDD Guidance

- Tests derive from behaviour the Spec defines.
- Cover the normal path and the important failure paths first.
- RED, GREEN, REFACTOR is a suggested order, not a required template per Ticket.
- Different Ticket types may use different test strategies.

### Consistency Check

Before approval, check and report specific findings with file and line evidence:

- Requirement to Code Plan: coverage, missing goals, requirements introduced without confirmation.
- Code Plan to Specs: a Feature without a Spec, a Feature absent from the plan, conflicts between Specs.
- Specs to Tickets: wrong parent, uncovered Spec requirement, out-of-scope Ticket, acceptance criteria that contradict the Spec, missing dependency, circular dependency.

The result is a finding list, not a score.

### Approval

- Three checkpoints are proposed: Requirement, Code Plan plus Specs, Ticket plan. A small requirement may merge them.
- Before approval no artifact is marked Development Ready.
- An approval is an explicit user action recorded with what was approved.

## Edge and Failure Cases

- The requirement is a PRD that contradicts itself: report both statements and ask, do not pick one.
- The requirement names technology the project does not use: report the conflict, do not silently redesign.
- The agent cannot resolve an ambiguity and proceeds anyway: the artifact must carry the assumption as open, and the consistency check must show it.
- The requirement is too small for a full pipeline: allow a single Feature, a single Spec, and a small Ticket set without forcing empty sections.
- The requirement is too large for one Code Plan: the pipeline must still produce one plan; the Feature list becomes the split.
- A Ticket depends on a Ticket in another Feature: the dependency is recorded in `dependencies.yaml`, and the order is validated.
- A cycle exists in the dependency graph: the check reports the cycle and the run does not reach Development Ready.
- A Spec changes after Tickets were written: affected Tickets are identified by their spec reference and version, and return to Review.
- A Ticket is completed but does not satisfy its Spec: the Spec stays the source of truth.
- The user edits an approved artifact by hand: the recorded approval no longer matches the file and the change counts as unapproved.
- A project has no `AGENTS.md`, no rules, or no issue tracker: the workflow still runs, and the artifacts state which context was unavailable.
- The agent loses its context mid-pipeline: persisted artifacts define progress, not conversation history.

## Constraints and Dependencies

- The requirement must be served by an agent, not a runtime. The repository has no model access and no orchestration engine.
- `sek` stays a standard-library Python package. Existing CLI tests must keep passing.
- `docs/cli-plan.md` currently forbids skill distribution and orchestration in the CLI; that non-goal was written for v0.1 and already conflicts with the v0.4 requirement.
- The repository's own convention puts PRDs and tickets in GitHub issues, while this workflow puts them in `.sek/planning/`. The two conventions must be reconciled or explicitly scoped.
- The v0.4 workflow owns per-run planning artifacts and a verification plan. This workflow owns per-feature, multi-run, committed planning artifacts. The boundary is defined: a Development Ready Feature is this workflow's output and a v0.4 run's input.
- This requirement ships before the v0.4 workflow machinery, which owns skill distribution and the `AGENTS.md` entry instruction. Whatever delivery mechanism this workflow needs must be added here, not assumed from v0.4.
- Engineering constraints come from `team/`, `tech/`, and the project's own `AGENTS.md`. Business requirements come from the user and the requirement documents. A conflict between the two is reported, never resolved silently.
- Loading every rule and every skill for every stage enlarges context and degrades output; load per stage.
- Artifacts must not contain secrets.

## Decisions

- **The source write-up is the requirement.** The user supplied "SEK Task Definition Workflow PRD v0.1" on 2026-12-10 and asked for it to be reviewed as the new requirement. Its MVP list, principles, and acceptance criteria are the baseline for this analysis. The review tests it; it does not treat it as a proposal to discard.
- **Release is v0.3, and it ships before the agent-workflows requirement.** The user split the planning work out on 2026-12-10, because v0.3 carried too much at once. The agent-workflows requirement moves to v0.4 at `docs/feature/v0.4/agent-workflows/`. This feature is the input side: it turns a requirement into approved Features and Tickets. The v0.4 runs consume those Tickets.
- **The v0.3 workflow produces committed planning artifacts, the v0.4 run produces uncommitted run artifacts.** Different lifecycle, different ownership. This document does not redesign the run workflow.
- **The design in `design-spec.md` is the chosen product shape.** Orchestration inside an existing coding agent, one agent with a role per stage, Strict and Adaptive modes, entry by `/sek-task-definition`, and a Planning Workspace under `.sek/planning/`.
- **Scope is the design's full MVP.** Both modes, Code Plan, Feature Specs, Tickets, dependency analysis, consistency check, approval, and persistence. The user supplied this after the size discussion, so the size risk recorded in finding 1 stays open rather than blocking.
- **Planning artifacts are Markdown files in `.sek/planning/`.** The feature does not use GitHub issues. The repository's issue convention still governs this repository's own planning documents.
- **A Stage is a handoff contract.** `stage-spec.md` fixes the contract fields and separates four responsibilities: Workflow orchestrates, Stage defines the boundary, Skill executes, Artifact hands off.
- **Decision authority has three classes.** Confirmed facts may be used. Derived information must carry its reasoning. Unconfirmed business decisions go to the user. The agent may not resolve them.
- **Strict mode approves each Feature Spec; Tickets are approved per stage.** Adaptive mode runs continuously and stops on key decisions plus the final approval.
- **Code Plan means requirement decomposition, not technical design.** On 2026-12-10 the user defined it as splitting one requirement into finer functional units: one login page becomes phone login, email login, forgot password, and sending a verification code. The artifact is the Feature list with each Feature's boundary, dependencies, and suggested order. Technical direction and implementation detail belong to the Specs and Tickets.
- **Code Planning is its own stage, before Feature Specification (option A).** The user confirmed it on 2026-12-10 with the analogy "the product person states the requirement, then the developer draws the task graph and splits the tasks". Stage 2 therefore takes the Requirement Brief and produces `code-plan.md`; the Feature Specification stage takes the Feature list from it and no longer performs the decomposition.
- **The stage model is five stages.** Requirement (`requirement-brief.md`), Code Planning (`code-plan.md` with the Feature DAG), Spec Definition (`specs/F001.md`), Ticket Breakdown (`tickets/T001.md` with the Ticket DAG), and Consistency Check (`reports/consistency-report.md`). The user fixed this on 2026-12-10.
- **The first four stages build downward, the fifth verifies across.** Requirement, Code Plan, Specs, and Tickets each consume the previous artifact and feed the next. The Consistency Check reads all four and produces a report, so it is a stage of its own rather than the tail of Ticket Breakdown.
- **Feature DAG belongs to Code Planning; Ticket DAG belongs to Ticket Breakdown.** A Spec is the detailed contract for one Feature, and Development Ready requires all five stages plus approval of the consistency report.
- **Adaptive merge conditions.** Single-Feature requirements may merge Stage 2 into Stage 1, and the Code Plan becomes a one-line Feature. The Stage 1 gate, each Spec approval, and the final report approval cannot be skipped. Stage 4 always produces at least one Ticket. A second Feature forces a stop and either user confirmation or an upgrade to Strict.
- **Per-Feature state lives in `metadata/workflow.yaml`.** One row per artifact with its status and approval hash, which is what drives "only recheck the affected part".
- **Acceptance criteria are numbered.** `AC-01`, `AC-02`, so Tickets and the consistency check can cite them.
- **Both entry forms are supported.** An explicit `/sek-task-definition` command and an `AGENTS.md` instruction that recognizes a requirement stated in chat. The command is the discoverable path; the instruction covers the habit of describing work conversationally.
- **Change Proposal ships in v0.3.** Without it, per-Spec approval cannot express "change one, leave the rest approved".
- **Development Ready hands off Tickets plus blocked-by edges.** Specs and the Code Plan travel with them. The precise format waits for v0.4.
- **This repository does not dogfood the workflow yet.** Decided on 2026-12-10. Revisit after the implementation is complete and the benchmark exists. The current `discussion.md` to PRD to tickets pipeline stays in use until then.
- **The consistency check is adversarial.** Stage 5 runs 2-3 independent reviewers, each with a different attack angle (coverage, contradiction, scope), none reading another's findings. A synthesizer role merges, deduplicates, and assigns severity. Independence comes from fresh context, not concurrency, so a host without subagents runs the passes sequentially.
- **The review is a sub-workflow, not a top-level workflow.** Stage 5 invokes it, the user still starts one workflow, and Development Ready remains one state. The definition lives in `consistency-review-workflow.md`, with 2-3 reviewers, a challenge round for blocking findings, and a report the user approves.
- **Approval happens inside the chat.** The user rejected a shell command on 2026-12-10 because the user talks to the coding agent and does not run a terminal. The agent may execute commands; the user will not. Any approval mechanism has to work through the conversation.
- **Approval is recorded as B1.** On 2026-12-10 the user chose the in-chat form: the agent records the artifact path, its sha256, the time, and the user's quoted confirmation. A later edit changes the hash and invalidates the approval. The guarantee is tamper evidence and traceability, not authenticity, and the documentation must say so. B2 (the user's own commit) stays available for teams that need a stronger signal.
- **The Code Plan keeps a short Global Constraints section (default).** `code-plan.md` is the Feature DAG, plus the project-wide constraints drawn from `team/` and `tech/` rules. Technical direction and implementation choices stay in the Spec and the Ticket. This keeps PRD AC3 satisfied without turning the Code Plan into a design document. Recorded as a default, reversible if the user disagrees.
- **Consistency findings are severity-based.** Structural findings block Development Ready: a Feature with no Spec, a Spec with no Ticket, a broken dependency, a cycle, a Ticket outside its Spec. Judgement findings do not block: vague wording, an undecided edge case, a missing non-functional detail. They may be approved with a recorded "known open" note. Severity is assigned by the check rules, not by the agent's discretion.
- **One requirement gets one workspace.** The user chose `.sek/planning/<requirement-slug>/` on 2026-12-10. Each workspace holds `requirement-brief.md`, `code-plan.md`, `specs/`, `tickets/`, `reports/`, and `metadata/`, and its Feature and Ticket IDs start at `F001` and `T001`. A second requirement creates a second workspace and leaves the first intact.
- **Tickets are tracer-bullet vertical slices with blocking edges.** Adopted from `to-tickets` on 2026-12-10. Each ticket cuts through every layer, is demoable on its own, and fits one fresh context window. Dependencies are "Blocked by" edges only; the PRD's required/optional split is dropped because a non-blocking edge does not gate anything. Every user story and acceptance criterion maps to at least one ticket, and uncovered items are flagged before the breakdown is approved.
- **`stage-spec-v2.md` is the working stage contract.** It restates the agreed five-stage model with the artifacts, gates, approval record, severity rule, and ticket model. The supplied v1.0 stays as the source. The v2 open items are listed in its §14 and mirror this document's Open Questions.
- **The approval state uses entry ids and a stage summary.** Each entry has `id`, `stage`, `status`, `artifacts` (path + sha256), `approved_at`, `said`, and `invalidated_by` when invalidated. A stage points at its active entries with `approval_id` or `approval_ids`. This shape came from the eollo run and replaces the earlier flat row example.

## Review Findings

The source requirement is stored verbatim in `requirement-source.md`. These findings come from reading it against the repository; section references point into that file.

**Blocking findings. Each needs a product decision before a PRD.**

1. **The MVP is as large as the release the user just rejected.** §13 lists 13 must-haves over nine stages, six artifact types, three approval points, and a three-seam consistency check. v0.3 was split because it carried too much at once; this requirement reintroduces that size in one feature.
2. **There is no entry trigger and no exit contract.** AC1 assumes that a stated requirement makes the agent run the pipeline, but nothing says how the agent knows to define rather than code. AC8 ends at Development Ready, and §14 question 12 leaves the handoff to the coding workflow open. The v0.4 requirement now exists as the consumer, so the exit contract can be defined.
3. **Approval is indistinguishable from the agent's own claim.** §8 puts approval in `status.yaml`, which the agent writes. AC8 then requires that an approved Spec not change silently. Nothing makes the approval a user action. This is the same defect the v0.4 discussion found in marker-based gates, and it is the product question behind "how is approval recorded".
4. **Approval granularity is undefined for a multi-feature plan.** §7.1 names three checkpoints and allows merging them for a small requirement. §11.3 encourages incremental generation. For four Features and twelve Tickets, nothing says whether the user approves the plan once, approves each Spec, or approves each Ticket set. The state model and the UX both depend on the answer.
5. **The state model is global, the artifacts are per-feature.** §8 keeps one `status.yaml` for the whole plan and §9 lists one linear state. That cannot express "F001 approved, F002 in review", yet AC8 requires tracking which Tickets need review after a Spec change.
6. **Traceability is asserted without identifiers.** §11.4 draws Requirement → Code Plan → Spec → Ticket → Acceptance Criteria, but no artifact assigns IDs to requirements or acceptance criteria, so the trace is prose. §8 also reuses `F001` and `T001` in every planning folder, so IDs collide across plans.
7. **Change Proposal is Should Have while AC8 requires it.** §13 puts Change Proposal and version management under Should Have. AC8's last two lines cannot be satisfied without them.
8. **The consistency check has no failure semantics.** §6.9 and AC7 require reporting findings. Nothing says whether a finding blocks approval, who resolves it, or whether the user may approve with findings open. AC4's "no unresolved conflicts between Specs" implies blocking, but no gate is defined.
9. **There is no small-change path.** Scenario A is one small feature, yet it still yields `requirement.md`, `code-plan.md`, a feature directory, Tickets, `status.yaml`, and `dependencies.yaml`. §5.3 allows a single Feature but keeps the full artifact set. For a bug fix or a one-file change the process costs more than it returns.
10. **The core promise has no acceptance test.** G2 and §6.3 forbid inventing business rules and forbid recording inference as fact. No AC tests either, and the consistency check does not check "this requirement statement has a user confirmation". The failure mode the product exists to prevent is unmeasured.

**Smaller defects, fixable in the text.**

11. G1 names two input sources; §5.1 lists six, including GitHub Issue and Bug Report; AC1 and AC2 cover two. State the MVP input set once.
12. §6.4 requires a "Technical Direction" in the Code Plan while §3 excludes implementation and §5.4 warns against early implementation limits. Say what depth is expected: constraints only, or architecture choices.
13. All acceptance criteria test capability. Nothing measures the outcome (for example, the rate of clarification questions versus invented rules, or rework after approval). An MVP may skip this, but the PRD should say what evidence would show the workflow worked.
14. Terminology drifts: "Code Plan", "Feature", "Ticket", "development task". Adjusting the templates is allowed, but the artifact names should be fixed so Tickets, runs, and Checks refer to the same objects.

## Design Review

The user supplied `design-spec.md` (Workflow Design Specification v0.1) on 2026-12-10. It fixes the product shape but not the trust model.

**Settled by the design.**

- Product type: orchestration inside an existing coding agent. One agent, one role per stage. No runtime and no multi-agent system.
- Entry: `/sek-task-definition`, then a mode choice before the requirement is read.
- Inputs: natural language and Markdown or PRD. Finding 11 is resolved.
- Small-change path: Adaptive mode. Finding 9 is answered in shape; the skip conditions are not written.
- Change management is part of the design rather than deferred. Finding 7 is partly answered, but §7 is missing from the MVP list.
- Scope is the design's 12 must-haves, including both modes, dependency analysis, the consistency check, and persistence.

**Still open from the earlier review.**

- Approval is still a statement, not an event. `metadata/workflow.yaml` is written by the agent, so nothing distinguishes a user approval from an agent claim. Finding 3.
- Granularity: in Strict mode one approval covers the whole Feature Specification stage, which may hold every Spec. Finding 4 remains for multi-feature plans.
- Global state: one `workflow.yaml` cannot drive "only recheck the affected Feature" without per-Feature status. Finding 5.
- IDs: no requirement or acceptance-criteria IDs, so traceability and affected-Ticket detection stay prose. Finding 6.
- Consistency outcome: the report ends with "the user reviews and approves", while the exit criteria forbid unresolved key issues. Finding 8 still needs one rule.
- Core promise: "no unconfirmed business assumption treated as fact" is an exit criterion with no verification method. Finding 10.
- Success measurement: no outcome metric. Finding 13.

**Introduced by the design.**

- **Planning unit.** `requirement.md` and `code-plan.md` sit directly under `.sek/planning/`, but the PRD used `.sek/planning/<feature>/`. A second requirement overwrites the first, and `F001`/`T001` collide. Either one workspace per requirement, or a requirement subfolder.
- **Mode is chosen before analysis.** Complexity is discovered during Requirement Understanding, so the mode is chosen with less information than the decision needs. Adaptive escalation and Strict de-escalation are undefined.
- **The Stage Engine has no definition.** The diagram shows one component enforcing order and gates, but no runtime exists. If the agent reads a skill and orders its own stages, every gate is honor-system. The design should either say gate enforcement is advisory or name the deterministic check.
- **The entry command contradicts the v0.4 decision.** v0.4 recorded "the entry point is an instruction, not a command, because developers state requirements in chat". The design requires `/sek-task-definition`. One of the two has to change, and the choice affects adoption and per-host support.
- **Adaptive skip conditions are absent.** "Skip a stage with a clear condition" is the whole of Adaptive, and no condition is listed, so the agent decides. The Stage Definitions in §13 must include them.
- **Final Review disagrees with the flowchart.** §3.1 draws Consistency Check to Development Ready with no approval box; §6 lists Final Review as a required approval.

## Stage Boundary Review

The user supplied `stage-spec.md` (Stage Boundary Specification v1.0) on 2026-12-10.

**Settled by this specification.**

- The stage model is three stages: Requirement Discovery, Feature Specification, Ticket Decomposition. A stage is a handoff contract, not a task list.
- The contract fields are fixed: Goal, Input, Execution Scope, Constraints, Skills, Output, Quality Criteria, Handoff Criteria, Human Gate.
- The Requirement Brief carries `REQ-001` and separates confirmed decisions, constraints, assumptions, and open questions. This answers the requirement-ID half of finding 6 and the fact-versus-assumption half of finding 10, at policy level.
- Stage 2 owns feature decomposition and defines behaviour, states, errors, edge cases, and acceptance criteria.
- Stage 3 owns Tickets, dependencies, implementation guidance, and the testing strategy. It returns to Stage 2 on a Change Proposal instead of rewriting behaviour.
- Strict mode approves each Feature Spec separately, which answers the Spec granularity question. Ticket approval stays stage-level.
- Adaptive mode may cross the Stage 1 gate with open questions, as long as they are marked and Stage 2 judges whether they affect Spec reliability.
- The decision authority table (confirmed facts, derived information, unconfirmed decisions) is the clearest rule so far for "do not invent business rules".

**Contradictions and gaps.**

- **Code Plan has no producing stage but is a required input.** §6.2 and §7.2 take an approved Code Plan as input, while §6.3 gives feature decomposition to Stage 2. A plan that already lists Features cannot come before the stage that creates them. Either a Code Planning stage returns, Stage 1 produces the plan, or the Code Plan is dropped.
- **The consistency check has no producing stage either**, but it is handoff criterion 7 for Development Ready. Nobody owns it, and the design spec's fifth stage is gone.
- **Two stage models now exist.** `design-spec.md` has five stages including Code Planning and Consistency Check; this document has three. The version numbers (0.1 versus 1.0) suggest this one supersedes, but the Code Plan references show the older model leaking through.
- **Approval is still not an event.** "meets the user's final approval requirement" has no definition, so any agent can write it.
- **Adaptive skip conditions are still not written.** §10 says "explicit conditions" and none appear; §12 defers the rules to the orchestration spec.
- **Artifact format changed silently.** The PRD and design say `requirement.md`; this document shows the Requirement Brief as YAML. The filename and format are unset.
- **Acceptance criteria still have no IDs.** `REQ-001` covers requirements only, so the Spec-to-AC-to-Ticket trace stays semantic.
- **Skill granularity is scaled up.** The §2.2 example gives Stage 1 four skills, which implies well over ten skills for the MVP. That is an effort change, not a defect, but it belongs in the scope estimate.
- **Acceptance expectations appear twice.** Stage 1 produces `acceptance_expectations` and Stage 2 produces Acceptance Criteria, with no rule for which one wins when they differ.

## Reusable Patterns in peibin-skills

The user pointed at `/Users/peibin/code/peibin-skills` on 2026-12-10 as a reference for the requirement, Spec, and Ticket stages. Three skills map onto the stages.

**`requirements-analysis` → Stage 1.** The discussion record already uses the structure the workflow needs: problem, users and outcomes, current experience, scope, required behaviour, edge cases, constraints, decisions, open questions, evidence, session log. It interviews one decision per turn, recommends an answer first, and resolves facts from the repository. The `requirement-brief.md` can use this structure with `REQ` IDs.

**`to-spec` → Stage 3.**
- Spec template: Problem Statement, Solution, User Stories, Success and Acceptance Criteria (observable outcomes, not components), Implementation Decisions (only material, ordered by cost of being wrong), Alternatives Considered, Open Design Questions, Testing Decisions, Out of Scope.
- It sketches the test seams first, confirms them with the user, and records them so ticket work and implementation reuse them.
- Rules worth keeping: no file paths or code snippets in a spec, because they go stale; keep decision-encoding snippets only when prose cannot carry the decision; preserve uncertainty instead of inventing agreement.

**`to-tickets` → Stage 4.**
- Tracer-bullet vertical slices: each cuts through every layer, is demoable on its own, and fits one fresh context window. Prefactoring lands first.
- Blocking edges instead of a generic dependency list: each ticket names the tickets that gate it. This replaces the PRD's required/optional split, because an optional edge is simply not a blocker.
- Every user story and acceptance criterion maps to at least one ticket, and anything uncovered is flagged. That is the Spec-to-Ticket half of the consistency check, performed during decomposition.
- The user is quizzed on granularity and edges before publishing.
- Wide refactors use expand-contract instead of a vertical slice.

**Divergence to keep in mind.** These skills publish to an issue tracker. The workflow writes files under `.sek/planning/<requirement>/`, so the templates carry over and the destination changes. `to-spec`'s Testing Decisions also overlap the v0.4 verification plan; decide later whether Stage 3 records test seams now or leaves them to the run.

## Open Questions

Product decisions that remain:

- **None blocking the PRD.** The remaining items are recorded under Deferred to Technical Design below.

## Deferred to Technical Design

- Consistency check implementation: deterministic checks, an LLM pass, or both, per reviewer.
- `metadata/workflow.yaml` schema, including the per-artifact status and approval hash fields.
- Consistency report schema beyond the fields listed in `consistency-review-workflow.md`.
- Requirement ingestion: the agent reads the file, or the user pastes it.
- How `/sek-task-definition` is provided on Codex, Claude Code, and OpenCode.
- The exact Development Ready handoff format, pending v0.4.
- Whether state transition is enforced by a tool or recorded by the agent.
- Whether a `degraded` independence report may pass Development Ready.

## Evidence

- `README.md` documents the CLI commands and the rule layout; there is no planning artifact or workflow.
- `docs/cli-plan.md` lists skill distribution and orchestration as v0.1 non-goals.
- `docs/agents/issue-tracker.md` says PRDs and tickets live as GitHub issues.
- `docs/agents/feature-docs.md` defines `docs/feature/<release>/<feature-slug>/discussion.md` and states that `to-spec` publishes the PRD to the issue tracker.
- `docs/feature/v0.4/agent-workflows/discussion.md` defines per-run planning artifacts under `.sek/runs/<run-id>/`, approval checkpoints, and an evidence-bound merge gate.
- `docs/feature/v0.2/sek-benchmark/discussion.md` claims release v0.2.
- `git tag` shows `v0.1.0` as the only release.
- Local skills `requirements-analysis`, `to-spec`, and `to-tickets` already implement the discussion, PRD, and ticket stages for this repository.
- The source write-up is the "SEK Task Definition Workflow PRD v0.1" supplied in this session, stored verbatim in `requirement-source.md`.
- The design is the "Workflow Design Specification v0.1" supplied in this session, stored verbatim in `design-spec.md`.
- The stage contracts are the "Stage Boundary Specification v1.0" supplied in this session, stored verbatim in `stage-spec.md`. The agreed five-stage version is written at `stage-spec-v2.md`.
- `/Users/peibin/code/peibin-skills` holds `requirements-analysis`, `to-spec`, and `to-tickets`, which map onto Stages 1, 3, and 4. Their templates and granularity rules are the reference for those stages.
- The formal PRD is GitHub issue #12. The implementation tickets are #13 to #19, with blocked-by edges.

## Session Log

### 2026-12-10

The user supplied "SEK Task Definition Workflow PRD v0.1" and asked for a review of the new requirement. Repository facts were gathered first. The write-up overlaps the agent-workflows requirement at the planning stage, and overlaps the existing `requirements-analysis`, `to-spec`, and `to-tickets` skills. Its distinct content is a per-feature, committed planning artifact set with traceability, a consistency check, and approval state. This document records the requirement as stated, the repository conflicts that affect it, and the open questions. Two conflicts need a decision before a PRD: the artifact home versus the GitHub-issue convention, and how a human approval is recorded so the agent cannot assert it. Status is `analyzing`.

### 2026-12-10 (release renumbered)

The user asked for this to become v0.3, before the agent-workflows requirement, because v0.3 carried too much at once. This document moves to `docs/feature/v0.3/task-definition/`; agent-workflows moves to `docs/feature/v0.4/agent-workflows/`. Consequence recorded under Constraints: this release cannot rely on the v0.4 skill-distribution plan, so the delivery mechanism becomes a v0.3 scope decision. The boundary is settled: this workflow ends at Development Ready and hands Tickets to a v0.4 run. Status stays `analyzing`; the next question is the delivery mechanism.

### 2026-12-10 (source stored, review findings recorded)

The user asked to stop on technical implementation, store the requirement document, and review the requirement text for problems. The PRD is now stored verbatim at `requirement-source.md`; this document's summary points to it. Ten blocking findings and four smaller defects are recorded under Review Findings. The five technical questions the user deferred are moved to Deferred to Technical Design. The most consequential finding is that the MVP repeats the scope the user had just rejected for v0.3, so the MVP cut is the next product question. Status stays `analyzing`.

### 2026-12-10 (design supplied)

The user supplied a Workflow Design Specification v0.1, stored verbatim at `design-spec.md`. It settles the product shape: orchestration in an existing coding agent, single agent with per-stage roles, Strict and Adaptive modes, a `/sek-task-definition` entry, and a Planning Workspace under `.sek/planning/`. Scope is the design's 12 must-haves, including both modes and persistence. The Design Review section records what the design settles, which earlier findings remain, and six issues it introduces. The material ones are the planning unit (one workspace per project or per requirement), approval still being agent-written, mode selection before complexity is known, the Stage Engine having no runtime, the entry command contradicting the v0.4 instruction decision, and Adaptive having no skip conditions. Status stays `analyzing`.

### 2026-12-10 (stage contracts supplied)

The user supplied the Stage Boundary Specification v1.0, stored verbatim at `stage-spec.md`. It fixes the contract fields, the three-stage model (Requirement Discovery, Feature Specification, Ticket Decomposition), `REQ-001` in the Requirement Brief, the three-class decision authority, and per-Spec approval in Strict mode. Two contradictions are recorded. The Code Plan is a required input to Stages 2 and 3 but no stage produces it, and Stage 2 owns the Feature decomposition that a Code Plan would contain. The consistency check is a Development Ready criterion but no stage owns it. That leaves two competing stage models with the design spec's five stages. Adaptive skip conditions, the approval event, and artifact file formats are still open. Status stays `analyzing`.

### 2026-12-10 (Code Plan defined)

The user defined the Code Plan as requirement decomposition rather than a technical design document: one requirement becomes finer functional units, such as one login page becoming phone login, email login, forgot password, and verification-code sending. The artifact is the Feature list with boundaries, dependencies, and order. That definition confirms the contradiction: the decomposition work is what Stage 2 does, yet Stage 2 is specified to receive an approved Code Plan. The resolution under discussion is a separate Code Planning stage before Feature Specification. Status stays `analyzing`.

### 2026-12-10 (stage model: Code Planning restored)

The user chose option A: Code Planning is its own stage before Feature Specification, described as "the product person states the requirement, then the developer draws the task graph and splits the tasks". The pipeline is now Requirement Discovery, Code Planning, Feature Specification, Ticket Decomposition, with the consistency check as the remaining structural question. Feature decomposition leaves Stage 2/3 and belongs to Code Planning. The earlier Code Plan contradiction is resolved. Next: whether the consistency check is a fifth stage or a gate inside Ticket Decomposition. Status stays `analyzing`.

### 2026-12-10 (five-stage model fixed)

The user chose a separate Consistency Check stage and gave the final structure: Requirement, Code Planning, Spec Definition, Ticket Breakdown, Consistency Check, with `requirement-brief.md`, `code-plan.md`, `specs/F001.md`, `tickets/T001.md`, and `reports/consistency-report.md`. The reason recorded is that the first four stages build downward while the fifth verifies across all of them, so it cannot be the tail of Ticket Breakdown. Feature DAG and Ticket DAG ownership, the Spec role, and the Development Ready condition are now fixed. Two issues remain from this model: the Code Plan is now a DAG while PRD AC3 still requires technical direction and global constraints in it, and the consistency report's blocking rule is undefined. The approval event remains the largest unresolved item because every stage depends on it. Status stays `analyzing`.

### 2026-12-10 (approval must stay in chat)

The user rejected the shell-command form of approval, because the user talks to the agent and would not open a terminal. This narrows the design: the approval action has to happen in the conversation. The distinction recorded is tamper evidence versus authenticity. A recorded artifact hash detects later edits, so B1 covers "approved then silently changed". It cannot prove the user approved, because an agent can write any confirmation the user could write. Authenticity needs an out-of-band channel such as the user's own git commit or the host's permission prompt. B1 is the practical default for v0.3. Status stays `analyzing`.

### 2026-12-10 (approval: B1)

The user accepted B1. Approval is a chat confirmation recorded as artifact path, sha256, time, and the user's quoted words, and an edit invalidates it. The record is documented as tamper-evident but not forgery-proof; B2 remains the stronger option for teams that need it. A reversible default was also recorded: `code-plan.md` keeps a short Global Constraints section so PRD AC3 holds, while technical direction stays in the Spec and the Ticket. Next: the rule for consistency findings. Status stays `analyzing`.

### 2026-12-10 (consistency findings: severity-based)

The user accepted the severity rule. Structural findings block Development Ready, judgement findings may be approved with a recorded open note, and the check rules assign severity. The five-stage loop is now closed: each stage has an artifact, an approval, and a failure path. Remaining material decisions are the planning unit, per-Feature state, mode escalation, acceptance-criteria IDs, and the change-proposal scope. Status stays `analyzing`.

### 2026-12-10 (one workspace per requirement; reference skills)

The user chose one workspace per requirement and pointed at `/Users/peibin/code/peibin-skills` as a reference for requirements, Specs, and Tickets. The three relevant skills were read. `requirements-analysis` supplies the Stage 1 record structure and the one-question interview. `to-spec` supplies the Spec template, the test-seam checkpoint, and the no-file-path rule. `to-tickets` supplies tracer-bullet slices, blocking edges, the full story-to-ticket coverage check, and the granularity quiz. These templates publish to an issue tracker, so the destination changes to `.sek/planning/<requirement>/`. The next decision is whether Stage 4 adopts the tracer-bullet and blocking-edge model in place of the PRD's required/optional dependencies. Status stays `analyzing`.

### 2026-12-10 (ticket model and stage contract v2)

The user adopted tracer-bullet vertical slices with "Blocked by" edges, dropping the required/optional split. `stage-spec-v2.md` was written as the agreed five-stage contract: Requirement, Code Planning, Spec Definition, Ticket Breakdown, Consistency Check, each with input, output, quality criteria, handoff criteria, and a human gate. It records the workspace path, the B1 approval record, the blocking/advisory severity rule, the three-class decision authority, and the Development Ready condition. v1.0 stays as the supplied source. Remaining items are the Adaptive merge conditions, per-Feature state, acceptance-criteria numbering, entry point, and the Coding Workflow handoff. Status stays `analyzing`.

### 2026-12-10 (defaults accepted)

The user accepted the remaining defaults. Adaptive may merge Stage 2 into Stage 1 for a single-Feature requirement, with the Stage 1, Spec, and final approvals kept. Per-artifact state lives in `metadata/workflow.yaml` with its approval hash. Acceptance criteria are numbered. Both the command and the `AGENTS.md` instruction are supported as entry points. Change Proposal ships in v0.3. Development Ready hands off Tickets with blocked-by edges, Specs, and the Code Plan. `stage-spec-v2.md` and this document were updated. Only repo dogfooding remains as a product question; the rest are technical design details. The analysis is ready to summarize for a PRD, pending the user's confirmation.

### 2026-12-10 (adversarial consistency review)

The user deferred repository dogfooding until after the implementation and the benchmark. The consistency check is now adversarial: 2-3 independent reviewers with distinct attack angles, a synthesizer that merges, deduplicates, and assigns severity, and sequential passes as the fallback when the host cannot spawn subagents. This is a deliberate exception to the design's single-agent positioning and to its MVP exclusion of multiple agents; only Stage 5 spawns reviewers. `stage-spec-v2.md` §8 records the execution method. Open: whether the review is a sub-workflow called by Stage 5 or a second top-level workflow. Status stays `analyzing`.

### 2026-12-10 (consistency review sub-workflow)

The user chose a sub-workflow and asked for the definition. `consistency-review-workflow.md` now specifies the three reviewer angles (coverage, contradiction, scope), the synthesizer, the independence protocol with `subagents`/`sequential`/`degraded` modes, two rounds (independent review, then challenge of blocking findings), the finding schema, the severity table, the report format, failure handling, and cost bounds. Stage 5 invokes it; the user still runs one workflow. No product question blocks the PRD now; the remaining items are technical design details. Status stays `analyzing`, pending the user's review of the sub-workflow.

### 2026-12-10 (ready for PRD)

The user reviewed the direction, accepted the sub-workflow, and asked for the PRD, then tickets, then implementation. Status is `ready-for-prd`. The formal PRD is published to the issue tracker, per `docs/agents/issue-tracker.md`, and the ticket breakdown follows in `to-tickets` form with blocked-by edges.

### 2026-12-10 (PRD and tickets published)

The PRD is issue #12. Seven implementation tickets were published with blocked-by edges: #13 T001 (Strict path through Requirement and Code Planning), #14 T002 (Spec Definition and Ticket Breakdown), #15 T003 (adversarial consistency review), #16 T004 (Adaptive mode), #17 T005 (Change Proposal), #18 T006 (distribution through `sek import`), #19 T007 (end-to-end login example). T001 is the first slice and is being implemented in this checkout, which already holds the task's uncommitted analysis.

### 2026-12-10 (implementation)

All seven tickets are implemented on branch `feat/task-definition`:

- `workflows/task-definition/` and `skills/task-definition/` with the five stage references, the three reviewer references, the synthesizer, approval record, adaptive mode, change proposal, and six artifact templates.
- `sek import` copies workflows and skills into `.sek/workflows/` and `.sek/skills/`, records them and their hashes in the manifest, lists them in the `AGENTS.md` block, keeps the import idempotent, and removes stale managed files.
- `examples/task-definition/login/`: a complete Strict-mode workspace with a four-Feature DAG, four Specs, four tickets, a consistency report, and eleven real approval hashes.

Checks: 48 CLI tests pass, the rule lint passes on 21 files, and the example's acceptance criteria all map to tickets with valid blocking edges. Nothing is committed yet.

### 2026-12-10 (first real run: eollo)

The workflow ran end to end in `/Users/peibin/code/eollo` against a shared ERC20 approval requirement. The workspace is `eollo/.sek/planning/shared-approval/`: one brief, one plan, one spec, four tickets, a consistency report, four Change Proposals, and approval hashes A014 to A017.

Two SEK follow-ups came out of the run:

- The imported `AGENTS.md` block still told agents to run `sek import`, which this release removed. Fixed in `src/sek/agents.py`, with a test.
- The run produced a richer approval state than `approval-record.md` documented: entry ids, status, an artifact list with hashes, and a stage summary. The reference, `stage-spec-v2.md` §9, and the login example now use that shape.

The run also surfaced project-side questions that stay in eollo: an amount-0 revocation assumption that became behaviour, an ambiguous amount field shape, and an owner-versus-signer mismatch. Those are not SEK changes.

### 2026-12-11 (ticket decomposition standard)

Adopted the first layer of the Ticket Decomposition Standard. Stage 4 now states that a ticket is the smallest independently verifiable delivery unit, adds four merge tests, requires a ticket type and a one-line reason the ticket exists separately, and only allows a prefactor, testing, migration, or foundation ticket with a named condition. Stage 2 now requires a one-line split rationale per Feature in the Code Plan.

Not adopted: YAML tickets, the `outputs` component list, storing both `blocked_by` and `blocks`, re-extracting requirements and acceptance criteria, and the full eight-phase workflow.
