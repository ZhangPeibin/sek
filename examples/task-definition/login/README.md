# Task Definition Example: Login Page

A complete workspace produced by the task-definition workflow in Strict mode.

## Files

```text
login/
├── README.md
├── requirement.md                 # the input, as the user supplied it
└── .sek/planning/login/
    ├── requirement-brief.md       # REQ-001
    ├── code-plan.md               # Feature DAG and global constraints
    ├── specs/                     # one Spec per Feature
    ├── tickets/                   # vertical slices with blocked-by edges
    ├── reports/consistency-report.md
    └── metadata/workflow.yaml     # mode and approval records
```

## What to inspect

- `code-plan.md`: four Features, one-line boundaries, an acyclic DAG, an order.
- `specs/F004-verification-code.md`: the shared capability that F001 and F003 depend on.
- `specs/F001-phone-login.md`: numbered acceptance criteria and a recorded test seam.
- `tickets/T002-phone-login.md`: a vertical slice, blocked by T001.
- `reports/consistency-report.md`: coverage matrix, one advisory, one refuted finding.
- `metadata/workflow.yaml`: each approval with the artifact hash.

## Reproduce

1. Start the workflow with `/sek-task-definition` and choose Strict mode.
2. Supply `requirement.md`.
3. Approve each stage at the gate.
4. Compare the produced workspace with this one.

The example is documentation, not a model test. The hashes in `metadata/workflow.yaml` match the files in this directory; editing any artifact invalidates its approval by design.
