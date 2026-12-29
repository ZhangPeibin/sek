from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/plan-it/scripts"))

import check_plan  # noqa: E402
import check_state  # noqa: E402
from planning_common import check_stage, check_verifications  # noqa: E402

SOURCE = """# Source

A user needs to sign in with an email and password.
"""

BRIEF = """# Requirement REQ-001: Password login

**Workspace:** `.sek/planning/login/`
**Source:** chat

## Problem

Users cannot sign in.

## Business Goal

Users can sign in with an email and password.

## Actors

- User: signs in.

## Known Requirements

- A user can sign in with an email and password.

## Business Constraints

- Sessions expire after 15 minutes idle.

## Confirmed Decisions

- Email is the login identifier.

## Assumptions

- None.

## Open Questions

- None.

## Acceptance Expectations

- A valid email and password opens the workspace.
"""

PLAN = """# Code Plan: Password login

**Workspace:** `.sek/planning/login/`
**Requirement:** REQ-001

## Goal

Ship password login.

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | Password login | Email and password sign-in only | A user can sign in |

## Split Rationale

- **F001**: The requirement has one capability, so it is not split.

## Feature Dependencies

None.

## Suggested Order

1. F001

## Global Constraints

- Sessions expire after 15 minutes idle. source: requirement-brief.md

## Open Questions

- None.
"""

SPEC = """# Feature Spec F001: Password login

**Feature:** F001
**Requirement:** REQ-001
**Code Plan:** `code-plan.md`

## Problem

Users cannot sign in.

## Goal

A user can sign in with email and password.

## Scope

Email and password sign-in.

## Out of Scope

Password reset.

## User Stories

1. As a user, I want to sign in, so that I can work.

## Functional Requirements

- A valid email and password opens the workspace.

## Business Rules

- Sessions expire after 15 minutes idle.

## State Transitions

- anonymous --valid credentials--> signed-in: the session starts.

## Error Handling

- Wrong password: show an error and stay signed out.

## Edge Cases

- Empty email: reject.

## Acceptance Criteria

- **AC-01**: A valid email and password opens the workspace. - demonstrated by: the login screen
- **AC-02**: A wrong password keeps the user signed out. - demonstrated by: the login screen

## Testing Decisions

- Seams: the login handler.
- Why these seams: one entry point.
- Prior art: none.

## Dependencies

- None.

## Open Questions

- None.
"""

TICKET = """# T001: Password login

**Parent Feature:** F001 Password login
**Spec:** `specs/F001-login.md`
**Type:** feature

## What to Build

A user can sign in with email and password.

## Why This Is a Separate Ticket

It delivers the only user-visible path and cannot merge with another ticket.

## Scope

Email and password sign-in.

## Out of Scope

Password reset.

## Requirements

- AC-01
- AC-02

## Blocked by

- None - can start immediately

## Implementation Guidance

Use the existing login handler.

## Testing Strategy

- Test a valid login.
- Test a wrong password.

## Acceptance Criteria

- [ ] AC-01 passes.
- [ ] AC-02 passes.

## Completion Criteria

- [ ] Tests pass.
- [ ] No unrelated changes.
"""

COMPACT_TICKET = """# T001: Password login

**Parent Feature:** F001 Password login
**Spec:** `specs/F001-login.md`
**Type:** feature

## Scope

Story 1 — Email and password sign-in.

## Out of Scope

Password reset.

## Blocked by

- None

## Testing Strategy

- Submit valid credentials on the login screen and check the workspace opens.
- Retry with a wrong password and check the user stays signed out.

## Acceptance Criteria

- [ ] AC-01
- [x] AC-02
"""

REPORT = """# Consistency Report

**Workspace:** `.sek/planning/login/`
**Requirement:** REQ-001

## Run

- Artifacts: 1 brief, 1 plan, 1 spec, 1 ticket
- Reviewers: coverage, contradiction, scope
- Independence: `subagents`
- Challenges: 0 blocking candidates

## Result

`PASS`

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|
| REQ-001 | F001 | specs/F001-login.md | T001 |

## Findings

None.

## Advisory and Known Open

None.

## Refuted

None.
"""

STAGES = ("requirement", "code-plan", "specs", "tickets", "final-check")
STAGE_STATUS = {
    "requirement": "approved",
    "code-plan": "verified",
    "specs": "verified",
    "tickets": "approved",
    "final-check": "approved",
}
STAGE_APPROVAL = {
    "requirement": "A001",
    "tickets": "A002",
    "final-check": "A003",
}
APPROVAL_ARTIFACTS = {
    "requirement": ["requirement-brief.md"],
    "tickets": ["code-plan.md", "specs/F001-login.md", "tickets/T001-login.md"],
    "final-check": ["reports/consistency-report.md"],
}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_text(
    workspace: Path,
    *,
    workflow: str | None = "plan-it@3",
    status: str = "done",
    stage_status: dict[str, str] | None = None,
    stage_approval: dict[str, str] | None = None,
    approval_artifacts: dict[str, list[str]] | None = None,
    approval_stage: dict[str, str] | None = None,
    stage_artifacts: dict[str, list[str]] | None = None,
) -> str:
    statuses = {**STAGE_STATUS, **(stage_status or {})}
    approvals_for_stage = {**STAGE_APPROVAL, **(stage_approval or {})}
    artifacts = {
        name: list(items)
        for name, items in (approval_artifacts or APPROVAL_ARTIFACTS).items()
    }
    approval_stage = approval_stage or {}
    stage_artifacts = stage_artifacts or {}
    ids = {"requirement": "A001", "tickets": "A002", "final-check": "A003"}
    lines: list[str] = []
    if workflow is not None:
        lines.append(f"workflow: {workflow}")
    lines.append(f"status: {status}")
    lines.append("publish: local")
    lines.append("stages:")
    for name in STAGES:
        lines.append(f"  {name}:")
        lines.append(f"    status: {statuses[name]}")
        if name in stage_artifacts:
            lines.append("    artifacts:")
            for item in stage_artifacts[name]:
                lines.append(f"      - {item}")
        if approvals_for_stage.get(name):
            lines.append(f"    approval_id: {approvals_for_stage[name]}")
    lines.append("approvals:")
    for name, items in artifacts.items():
        lines.append(f"  - id: {ids[name]}")
        lines.append(f"    stage: {approval_stage.get(name, name)}")
        lines.append("    status: approved")
        lines.append("    artifacts:")
        for item in items:
            lines.append(f"      - artifact: {item}")
            lines.append(f"        sha256: {sha(workspace / item)}")
        lines.append("    approved_at: 2026-12-14T00:00:00+08:00")
        lines.append('    said: "Approved."')
    return "\n".join(lines) + "\n"


def legacy_state_text(workspace: Path) -> str:
    plan = [
        "requirement-brief.md",
        "code-plan.md",
        "specs/F001-login.md",
        "tickets/T001-login.md",
    ]
    review = ["reports/consistency-report.md"]
    lines = [
        "status: done",
        "publish: local",
        "stages:",
        "  plan:",
        "    status: approved",
        "    artifacts:",
        *[f"      - {item}" for item in plan],
        "    approval_id: A001",
        "  review:",
        "    status: approved",
        "    artifacts:",
        *[f"      - {item}" for item in review],
        "    approval_id: A002",
        "approvals:",
        "  - id: A001",
        "    stage: plan",
        "    status: approved",
        "    artifacts:",
        *[
            line
            for item in plan
            for line in (
                f"      - artifact: {item}",
                f"        sha256: {sha(workspace / item)}",
            )
        ],
        "    approved_at: 2026-12-14T00:00:00+08:00",
        '    said: "Approved."',
        "  - id: A002",
        "    stage: review",
        "    status: approved",
        "    artifacts:",
        *[
            line
            for item in review
            for line in (
                f"      - artifact: {item}",
                f"        sha256: {sha(workspace / item)}",
            )
        ],
        "    approved_at: 2026-12-14T00:00:00+08:00",
        '    said: "Approved."',
    ]
    return "\n".join(lines) + "\n"


def verification_text(
    workspace: Path,
    stage: str,
    inputs: list[str],
    *,
    feature: str | None = None,
    verdict: str = "pass",
    verifier: str = "subagent (fresh)",
    findings: str = "None.",
    checked: str = "One check.",
) -> str:
    lines = ["# Verification", "", f"**Stage:** {stage}"]
    if feature:
        lines.append(f"**Feature:** {feature}")
    lines.extend(
        [
            f"**Verdict:** {verdict}",
            f"**Verifier:** {verifier}",
            "",
            "**Inputs:**",
        ]
    )
    for name in inputs:
        lines.append(f"- `{name}`: {sha(workspace / name)}")
    lines.extend(["", "## Checked", "", f"- {checked}" if checked else "", "", "## Findings", "", findings, ""])
    return "\n".join(lines)


VERIFICATION_INPUTS = {
    "requirement": ["metadata/requirement-source.md", "requirement-brief.md"],
    "code-plan": ["requirement-brief.md", "code-plan.md"],
    "specs": ["code-plan.md", "specs/F001-login.md"],
    "tickets": ["specs/F001-login.md", "tickets/T001-login.md"],
}


def build_workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / ".sek/planning/login"
    write(workspace / "metadata/requirement-source.md", SOURCE)
    write(workspace / "requirement-brief.md", BRIEF)
    write(workspace / "code-plan.md", PLAN)
    write(workspace / "specs/F001-login.md", SPEC)
    write(workspace / "tickets/T001-login.md", TICKET)
    write(workspace / "reports/consistency-report.md", REPORT)
    for stage, inputs in VERIFICATION_INPUTS.items():
        feature = "F001" if stage in ("specs", "tickets") else None
        name = f"{feature}.md" if feature else f"{stage}.md"
        folder = "metadata/verification" if feature is None else f"metadata/verification/{stage}"
        write(
            workspace / folder / name,
            verification_text(workspace, stage, inputs, feature=feature),
        )
    write(workspace / "metadata/workflow.yaml", state_text(workspace))
    return workspace


def test_counts_criteria_per_spec_and_ignores_mentions_outside_acceptance(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    second = SPEC.replace("F001", "F002") + "\n## Notes\nSee AC-99 in another spec.\n"
    write(workspace / "specs/F002-session.md", second)

    assert check_plan.counts(workspace).endswith("criteria: 4")


def test_full_check_lists_spec_local_coverage_and_reasons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = build_workspace(tmp_path)
    plan = PLAN.replace(
        "A user can sign in |",
        "A user can sign in |\n| F002 | Sessions | Expiry | Sign out |",
    ).replace("## Split Rationale", "## Split Rationale\n\n- **F002**: Separate session.").replace(
        "1. F001", "1. F001\n2. F002"
    )
    write(workspace / "code-plan.md", plan)
    write(workspace / "specs/F002-session.md", SPEC.replace("F001", "F002").replace(
        "## Functional Requirements", "2. As a user, I want an alert.\n\n## Functional Requirements"
    ))
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET)
    write(workspace / "tickets/T002-retry.md", COMPACT_TICKET.replace(
        "T001", "T002"
    ).replace("- None", "- T001").replace("Story 1", "故事 1"))
    second = COMPACT_TICKET.replace("F001-login", "F002-session").replace(
        "F001", "F002"
    ).replace("T001", "T003").replace("- [x] AC-02", "").replace(
        "Password reset.", "- Excluded: Story 2 — Alerts deferred\n- Excluded: AC-02 — Separate flow"
    )
    write(workspace / "tickets/T003-session.md", second)
    monkeypatch.setattr(sys, "argv", ["check_plan.py", "--stage", "all", str(workspace)])
    assert check_plan.main() == 0
    output = capsys.readouterr().out
    assert "specs/F001-login.md Story 1 covered: T001, T002" in output
    assert "specs/F001-login.md AC-01 covered: T001, T002" in output
    assert "specs/F002-session.md AC-01 covered: T003" in output
    assert "specs/F002-session.md Story 2 excluded: T003 — Alerts deferred" in output
    assert "specs/F002-session.md AC-02 excluded: T003 — Separate flow" in output
    assert "stories: 3  covered: 2  excluded: 1  missing: 0" in output
    assert "criteria: 4  covered: 3  excluded: 1  missing: 0" in output


@pytest.mark.parametrize(("old", "new", "finding"), [
    ("Story 1", "Story 9", "T001-login.md: Story 9 is not in specs/F001-login.md"),
    ("AC-01", "AC-99", "T001-login.md: AC-99 is not in specs/F001-login.md"),
    ("Story 1", "Compare with Story 1", "Story 1 in specs/F001-login.md is not covered"),
    ("Story 1", "Sign in", "Story 1 in specs/F001-login.md is not covered"),
    ("- [x] AC-02", "", "AC-02 in specs/F001-login.md is not covered"),
    ("Password reset.", "Excluded: Story 1 —", "T001-login.md: Story 1 exclusion has no reason"),
    ("Password reset.", "Excluded: AC-02", "T001-login.md: AC-02 exclusion has no reason"),
    ("Password reset.", "Excluded: AC-99 — Later", "T001-login.md: AC-99 is not in specs/F001-login.md"),
    ("- None", "- None\n- T999", "T001-login.md: blocked by T999"),
    ("- None", "- T999", "T001-login.md: blocked by T999"),
    ("- None", "- T002", "T001 -> T002 -> T001"),
])
def test_full_check_locates_findings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    old: str, new: str, finding: str,
) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET.replace(old, new))
    if new == "- T002":
        write(workspace / "tickets/T002-retry.md", COMPACT_TICKET.replace(
            "T001", "T002"
        ).replace("- None", "- T001"))
    monkeypatch.setattr(sys, "argv", ["check_plan.py", str(workspace)])
    assert check_plan.main() == 1
    assert finding in capsys.readouterr().out


def test_full_check_leaves_legacy_story_review_and_approvals_intact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = build_workspace(tmp_path)
    records = {p: sha(p) for p in (workspace / "metadata").rglob("*") if p.is_file()}
    monkeypatch.setattr(sys, "argv", ["check_plan.py", str(workspace)])
    assert check_plan.main() == 0
    output = capsys.readouterr().out
    assert "specs/F001-login.md Story 1 needs independent review" in output
    assert "Story 1 covered" not in output
    assert records == {p: sha(p) for p in (workspace / "metadata").rglob("*") if p.is_file()}
    assert check_verifications(workspace) == []
    assert check_state.check(workspace) == []


def test_clean_workspace_passes_every_gate(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    for stage in ("requirement", "code-plan", "specs", "tickets", "all"):
        assert check_stage(workspace, stage) == []
    assert check_verifications(workspace) == []
    assert check_state.check(workspace) == []


def test_requirement_missing_section(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "requirement-brief.md").write_text(
        BRIEF.replace("## Business Goal", "## Goal"), encoding="utf-8"
    )
    problems = check_stage(workspace, "requirement")
    assert any("missing section Business Goal" in problem for problem in problems)


def test_plan_feature_cycle(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    plan = PLAN.replace(
        "## Feature List\n\n| ID | Feature | Boundary | Independent Value |\n|---|---|---|---|\n| F001 | Password login | Email and password sign-in only | A user can sign in |",
        "## Feature List\n\n| ID | Feature | Boundary | Independent Value |\n|---|---|---|---|\n"
        "| F001 | Password login | Email and password sign-in only | A user can sign in |\n"
        "| F002 | Email login | Email sign-in only | A user can sign in |",
    ).replace(
        "## Split Rationale\n\n- **F001**: The requirement has one capability, so it is not split.",
        "## Split Rationale\n\n- **F001**: Separate login path.\n- **F002**: Separate login path.",
    ).replace(
        "## Feature Dependencies\n\nNone.",
        "## Feature Dependencies\n\nF001 --> F002\nF002 --> F001",
    ).replace(
        "1. F001",
        "1. F001\n2. F002",
    )
    (workspace / "code-plan.md").write_text(plan, encoding="utf-8")
    problems = check_stage(workspace, "code-plan")
    assert any("cycle" in problem for problem in problems)


def test_spec_without_demonstrated_by(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "specs/F001-login.md").write_text(
        SPEC.replace(" - demonstrated by: the login screen", ""), encoding="utf-8"
    )
    problems = check_stage(workspace, "specs")
    assert any("demonstrated by" in problem for problem in problems)


@pytest.mark.parametrize("label", ["**AC-01**", "AC-01", "`AC-01`"])
def test_legacy_ticket_accepts_spec_definition_with_cross_reference(
    tmp_path: Path, label: str
) -> None:
    workspace = build_workspace(tmp_path)
    spec = SPEC.replace("**AC-01**", label).replace(
        "A wrong password", "Unlike AC-01, a wrong password"
    )
    write(workspace / "specs/F001-login.md", spec)
    assert check_stage(workspace, "specs") == []
    assert check_stage(workspace, "tickets") == []


@pytest.mark.parametrize("ticket", [COMPACT_TICKET, TICKET], ids=["compact", "legacy"])
def test_duplicate_ticket_acceptance_sections_fail(tmp_path: Path, ticket: str) -> None:
    workspace = build_workspace(tmp_path)
    path = workspace / "tickets/T001-login.md"
    write(path, ticket + "\n## Acceptance Criteria\n\n- [ ] AC-99\n")
    for stage in ("tickets", "all"):
        summary = []
        problems = check_stage(workspace, stage, summary)
        assert f"{path.name}: duplicate Acceptance Criteria sections" in problems
        assert all("T001" not in row.tickets for row in summary)


def test_duplicate_spec_acceptance_sections_fail(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET)
    path = workspace / "specs/F001-login.md"
    write(path, SPEC + "\n##  Acceptance Criteria  \n\n- **AC-99**: Another criterion.\n")
    for stage in ("specs", "tickets", "all"):
        problems = check_stage(workspace, stage)
        assert problems.count(f"{path.name}: duplicate Acceptance Criteria sections") == 1


def test_compact_ticket_resolves_only_its_declared_spec(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET)
    plan = PLAN.replace(
        "A user can sign in |",
        "A user can sign in |\n| F002 | Sessions | Expiry | Sign out |",
    )
    write(workspace / "code-plan.md", plan)
    second = workspace / "specs/F002-session.md"
    spec = SPEC.replace("F001", "F002").replace(
        "A valid email and password opens the workspace.", "An expired session ends."
    )
    write(second, spec)
    write(
        workspace / "tickets/T002-session.md",
        COMPACT_TICKET.replace("T001", "T002").replace("F001-login", "F002-session")
        .replace("F001", "F002").replace("- None", "- T001"),
    )
    assert check_stage(workspace, "tickets") == []

    without_first = "\n".join(
        line for line in spec.splitlines() if not line.startswith("- **AC-01**:")
    )
    write(
        second,
        without_first.replace("A wrong password", "Unlike F001 AC-01, a wrong password"),
    )
    assert "T002-session.md: AC-01 is not in specs/F002-session.md" in check_stage(
        workspace, "tickets"
    )
    second.unlink()
    assert "T002-session.md: Spec specs/F002-session.md does not exist" in check_stage(
        workspace, "tickets"
    )


@pytest.mark.parametrize("entry", ["- AC-01", "- [ ] AC-01 passes.", "- [ ] AC-01\n- [X] AC-01"])
def test_compact_ticket_requires_unique_id_checkboxes(tmp_path: Path, entry: str) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET.replace("- [ ] AC-01", entry))
    assert any(
        "T001-login.md" in problem and "AC-01" in problem
        for problem in check_stage(workspace, "tickets")
    )


def test_missing_only_spec_still_identifies_ticket(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(workspace / "tickets/T001-login.md", COMPACT_TICKET)
    (workspace / "specs/F001-login.md").unlink()
    assert "T001-login.md: Spec specs/F001-login.md does not exist" in check_stage(
        workspace, "tickets"
    )


def test_ticket_with_unknown_criterion(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "tickets/T001-login.md").write_text(
        TICKET.replace("- AC-01\n- AC-02", "- AC-01\n- AC-99"), encoding="utf-8"
    )
    problems = check_stage(workspace, "tickets")
    assert any("AC-99" in problem for problem in problems)


def test_ticket_with_dangling_edge(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "tickets/T001-login.md").write_text(
        TICKET.replace("- None - can start immediately", "- T999"), encoding="utf-8"
    )
    problems = check_stage(workspace, "tickets")
    assert any("T999" in problem for problem in problems)


def test_spec_verification_must_use_code_plan_and_spec(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/verification/specs/F001.md",
        verification_text(
            workspace,
            "specs",
            ["requirement-brief.md", "specs/F001-login.md"],
            feature="F001",
        ),
    )
    problems = check_verifications(workspace)
    assert any("code-plan.md is missing" in problem for problem in problems)
    assert any("requirement-brief.md is not part of this gate" in problem for problem in problems)


def test_stale_verification_hash(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "code-plan.md").write_text(PLAN + "\n", encoding="utf-8")
    problems = check_verifications(workspace)
    assert any("hash mismatch for code-plan.md" in problem for problem in problems)


def test_pass_with_blocking_level_is_rejected(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/verification/specs/F001.md",
        verification_text(
            workspace,
            "specs",
            VERIFICATION_INPUTS["specs"],
            feature="F001",
            findings="- [L1] The login identifier is not confirmed.",
        ),
    )
    problems = check_verifications(workspace)
    assert any("verdict is pass but has an L1 or L2 finding" in problem for problem in problems)


def test_plan_approval_missing_artifact(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    approvals = {name: list(items) for name, items in APPROVAL_ARTIFACTS.items()}
    approvals["tickets"] = ["code-plan.md", "tickets/T001-login.md"]
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, approval_artifacts=approvals), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("stage tickets: approval does not cover specs/F001-login.md" in problem for problem in problems)


def test_state_approval_covers_extra_artifact(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    approvals = {name: list(items) for name, items in APPROVAL_ARTIFACTS.items()}
    approvals["requirement"] = ["requirement-brief.md", "code-plan.md"]
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, approval_artifacts=approvals), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("approval covers extra code-plan.md" in problem for problem in problems)


def test_verify_only_stage_must_be_verified(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, stage_status={"code-plan": "approved"}), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("stage code-plan is 'approved', expected 'verified'" in problem for problem in problems)


def test_stage_artifacts_are_derived(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, stage_artifacts={"code-plan": ["code-plan.md"]}),
        encoding="utf-8",
    )
    problems = check_state.check(workspace)
    assert any("stage code-plan has an artifacts list" in problem for problem in problems)


def test_state_wrong_stage(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, approval_stage={"requirement": "specs"}), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("expected requirement" in problem for problem in problems)


def test_state_missing_verification(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/verification/specs/F001.md").unlink()
    problems = check_state.check(workspace)
    assert any("metadata/verification/specs/F001.md: missing" in problem for problem in problems)


def test_state_blocked_report(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "reports/consistency-report.md").write_text(
        REPORT.replace("`PASS`", "`BLOCKED`"), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("Result is not PASS" in problem for problem in problems)


def test_state_status_must_be_done(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, status="in-progress"), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("not 'done'" in problem for problem in problems)


def test_legacy_two_stage_state_still_passes(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        legacy_state_text(workspace), encoding="utf-8"
    )
    assert check_state.check(workspace) == []


def test_verification_needs_a_checked_section(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/verification/specs/F001.md",
        verification_text(
            workspace,
            "specs",
            VERIFICATION_INPUTS["specs"],
            feature="F001",
            checked="",
        ),
    )
    problems = check_verifications(workspace)
    assert any("Checked section is empty" in problem for problem in problems)


def test_verification_needs_a_fresh_verifier(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    write(
        workspace / "metadata/verification/specs/F001.md",
        verification_text(
            workspace,
            "specs",
            VERIFICATION_INPUTS["specs"],
            feature="F001",
            verifier="subagent",
        ),
    )
    problems = check_verifications(workspace)
    assert any("verifier is not a fresh context" in problem for problem in problems)


def test_state_rejects_traversal_artifact(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    text = state_text(workspace)
    text = text.replace(
        "- artifact: requirement-brief.md",
        "- artifact: ../outside.md",
    ).replace(sha(workspace / "requirement-brief.md"), "0" * 64)
    (workspace / "metadata/workflow.yaml").write_text(text, encoding="utf-8")
    problems = check_state.check(workspace)
    assert any("invalid artifact path" in problem for problem in problems)


def test_new_state_without_workflow_key_is_rejected(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    (workspace / "metadata/workflow.yaml").write_text(
        state_text(workspace, workflow=None), encoding="utf-8"
    )
    problems = check_state.check(workspace)
    assert any("workflow key is missing" in problem for problem in problems)


def test_state_rejects_unknown_key(tmp_path: Path) -> None:
    workspace = build_workspace(tmp_path)
    text = (workspace / "metadata/workflow.yaml").read_text(encoding="utf-8")
    (workspace / "metadata/workflow.yaml").write_text(
        text.replace("status: done", "status: done\nmystery: yes", 1),
        encoding="utf-8",
    )
    problems = check_state.check(workspace)
    assert any("unknown top-level key" in problem for problem in problems)
