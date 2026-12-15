# Code Planning

**Goal:** Turn the approved Requirement Brief into a Feature DAG and global constraints.

## Input

- The approved `requirement-brief.md`.
- The project structure, stack, and existing modules.
- The applicable `rules/team/` and `rules/tech/` rules, and any ADRs.

## Process

1. Read the brief and project; note existing constraints.
2. Split by business capability, not by file, table, layer, or delivery channel.
3. Build the Feature DAG and derive the implementation order from it.
4. Record global constraints, each with its source (rule, ADR, or existing module).
5. Write `code-plan.md` from `assets/code-plan.md`.
6. Run the producing-stage loop in `SKILL.md` for `references/verify/code-plan.md`; start one verifier for the whole stage.

## Rules

- A simple requirement may have one Feature; do not split to look thorough.
- Same actor, same outcome, different delivery channel: one Feature. Different credentials, rules, errors, or security handling: separate Features.
- Leave Feature behavior, libraries, architecture, and tickets to later stages.

## Output

`code-plan.md`.
