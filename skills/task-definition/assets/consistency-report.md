# Consistency Report

**Workspace:** `.sek/planning/<slug>/`
**Requirement:** REQ-001

## Run

- Artifacts: <n> brief, <n> plan, <n> specs, <n> tickets
- Verifications: <n> fresh records
- Approvals: <n> stage approvals
- Reviewers: coverage, contradiction, scope
- Independence: `subagents` | `sequential` | `degraded`
- Challenges: <n> blocking candidates

## Result

`PASS` | `BLOCKED` | `CANNOT REVIEW`

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|
| REQ-001 | F001 | specs/F001-<slug>.md | T001, T002 |

## Findings

### C-001 [blocking] [confirmed] <title>

- **Angle:** coverage
- **Location:** `specs/F003-<slug>.md#acceptance-criteria` (`AC-03`)
- **Evidence:** <quote from the artifact>
- **Affected:** `tickets/`
- **Suggested fix:** <what to change>
- **Challenge:** confirmed by <reviewer>, <evidence>

## Advisory and Known Open

An advisory finding is L3. Record it here. The report approval accepts it.

| ID | Finding | Level | Disposition |
|---|---|---|---|
| C-004 | <finding> | L3 | <what was done, or why it is accepted> |

## Refuted

| ID | Original claim | Reason |
|---|---|---|
| C-007 | <claim> | <why it does not hold> |
