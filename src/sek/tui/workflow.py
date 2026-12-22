"""Pure workflow stage and sub-flow state derivation for the TUI Workflow view."""

from __future__ import annotations

from dataclasses import dataclass

from . import metrics

STAGES = (
    "requirement",
    "code-plan",
    "specs",
    "tickets",
    "final-check",
    "implement",
    "verify",
)

STAGE_LABELS = {
    "requirement": "Requirement",
    "code-plan": "Code Plan",
    "specs": "Specs",
    "tickets": "Tickets",
    "final-check": "Final Check",
    "implement": "Implement",
    "verify": "Verify",
}

DONE_STAGE_STATUSES = ("approved", "verified")


@dataclass(frozen=True)
class Step:
    label: str
    status: str


@dataclass(frozen=True)
class Branch:
    label: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Flow:
    steps: tuple[Step, ...]
    branches: tuple[Branch, ...] = ()


def _stage_map(workspace: dict) -> dict[str, dict]:
    raw = workspace.get("stages") if isinstance(workspace, dict) else None
    if not isinstance(raw, list):
        return {}
    return {
        str(item.get("id")): item
        for item in raw
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def _stage_status(stage: dict | None) -> str:
    if not isinstance(stage, dict):
        return "pending"
    return str(stage.get("status") or "pending")


def _artifacts(stage: dict) -> list[str]:
    raw = stage.get("artifacts")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, str)]


def _checks(stage: dict) -> list[str]:
    raw = stage.get("checks")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, str)]


def _verification(stage: dict) -> tuple[list[dict], list[str]]:
    verification = stage.get("verification")
    if not isinstance(verification, dict):
        return [], []
    records = [
        item for item in verification.get("records") or [] if isinstance(item, dict)
    ]
    problems = [
        item for item in verification.get("problems") or [] if isinstance(item, str)
    ]
    return records, problems


def _check_status(stage: dict) -> str:
    status = _stage_status(stage)
    checks = _checks(stage)
    records, problems = _verification(stage)
    started = bool(_artifacts(stage)) or bool(records)
    if status in DONE_STAGE_STATUSES:
        return "verified"
    if status == "needs-attention":
        return "needs-attention"
    if checks or problems:
        if started or status != "pending":
            return "needs-attention"
        return "pending"
    if status in ("awaiting-approval", "in-progress"):
        return "verified"
    if started:
        return "verified"
    return "pending"


def _verify_status(stage: dict) -> str:
    status = _stage_status(stage)
    records, problems = _verification(stage)
    if stage.get("verification_failed") or stage.get("stale"):
        return "needs-attention"
    if status == "needs-attention":
        return "needs-attention"
    if records:
        passed = sum(
            1 for record in records if str(record.get("verdict") or "") == "pass"
        )
        if passed == len(records) and not problems:
            return "verified"
        return "needs-attention"
    if status in ("approved", "verified", "awaiting-approval") and not problems:
        return "verified"
    if status == "in-progress":
        return "in-progress"
    return "pending"


def _verify_counts(stage: dict) -> tuple[int, int]:
    records, _ = _verification(stage)
    if not records:
        return 0, 0
    passed = sum(
        1 for record in records if str(record.get("verdict") or "") == "pass"
    )
    return passed, len(records)


def _approval_status(stage: dict) -> str:
    status = _stage_status(stage)
    approval = stage.get("approval")
    if isinstance(approval, dict):
        problems = approval.get("problems")
        if isinstance(problems, list) and problems:
            return "needs-attention"
    if status == "approved":
        return "approved"
    if status == "awaiting-approval":
        return "awaiting-approval"
    if status == "needs-attention":
        return "needs-attention"
    return "pending"


def _requirement_flow(stages: dict[str, dict]) -> Flow:
    stage = stages.get("requirement") or {}
    artifacts = _artifacts(stage)
    source = stage.get("source")
    source_done = source if isinstance(source, bool) else bool(artifacts)
    return Flow(
        steps=(
            Step("抓取来源", "verified" if source_done else "pending"),
            Step(
                "写 brief",
                "verified" if "requirement-brief.md" in artifacts else "pending",
            ),
            Step("checks", _check_status(stage)),
            Step("独立 verify", _verify_status(stage)),
            Step("审批", _approval_status(stage)),
        )
    )


def _code_plan_flow(stages: dict[str, dict]) -> Flow:
    stage = stages.get("code-plan") or {}
    requirement_done = (
        _stage_status(stages.get("requirement")) in DONE_STAGE_STATUSES
    )
    artifacts = _artifacts(stage)
    return Flow(
        steps=(
            Step("读 brief", "verified" if requirement_done else "pending"),
            Step("写 plan", "verified" if "code-plan.md" in artifacts else "pending"),
            Step("checks", _check_status(stage)),
            Step("verify", _verify_status(stage)),
        )
    )


def _specs_flow(stages: dict[str, dict]) -> Flow:
    stage = stages.get("specs") or {}
    plan_done = _stage_status(stages.get("code-plan")) in DONE_STAGE_STATUSES
    specs = [item for item in _artifacts(stage) if item.startswith("specs/")]
    passed, total = _verify_counts(stage)
    return Flow(
        steps=(
            Step("读 plan", "verified" if plan_done else "pending"),
            Step(
                f"写 specs ({len(specs)})" if specs else "写 specs",
                "verified" if specs else "pending",
            ),
            Step("checks", _check_status(stage)),
            Step(
                f"verify {passed}/{total}" if total else "verify",
                _verify_status(stage),
            ),
        )
    )


def _tickets_flow(stages: dict[str, dict]) -> Flow:
    stage = stages.get("tickets") or {}
    specs_done = _stage_status(stages.get("specs")) in DONE_STAGE_STATUSES
    tickets = [
        item for item in _artifacts(stage) if item.startswith("tickets/")
    ]
    passed, total = _verify_counts(stage)
    return Flow(
        steps=(
            Step("读 specs", "verified" if specs_done else "pending"),
            Step(
                f"写 tickets ({len(tickets)})" if tickets else "写 tickets",
                "verified" if tickets else "pending",
            ),
            Step("checks", _check_status(stage)),
            Step(
                f"verify {passed}/{total}" if total else "verify",
                _verify_status(stage),
            ),
            Step("Plan 审批", _approval_status(stage)),
        )
    )


def _final_check_flow(stages: dict[str, dict]) -> Flow:
    stage = stages.get("final-check") or {}
    status = _stage_status(stage)
    checks = _checks(stage)
    _, problems = _verification(stage)
    report_written = "reports/consistency-report.md" in _artifacts(stage)
    if status in DONE_STAGE_STATUSES:
        inventory = "verified"
    elif status == "needs-attention":
        inventory = "needs-attention"
    elif status in ("awaiting-approval", "in-progress"):
        inventory = (
            "verified" if not checks and not problems else "needs-attention"
        )
    else:
        inventory = "pending"
    if status in ("approved", "verified", "awaiting-approval"):
        reviewers = "verified"
    elif status == "in-progress":
        reviewers = "in-progress"
    elif status == "needs-attention":
        reviewers = "needs-attention"
    else:
        reviewers = "pending"
    return Flow(
        steps=(
            Step("清单/新鲜度", inventory),
            Step("reviewers", reviewers),
            Step("写 report", "verified" if report_written else "pending"),
            Step("Report 审批", _approval_status(stage)),
        )
    )


def implementation_counts(workspace: dict) -> dict[str, int]:
    tickets = metrics.workspace_tickets(workspace)
    counts = {
        "pending": 0,
        "developing": 0,
        "verifying": 0,
        "verified": 0,
        "retrying": 0,
        "failed": 0,
        "blocked": 0,
    }
    implementation = workspace.get("implementation")
    if not metrics.uses_implementation(workspace):
        counts["pending"] = len(tickets)
        return counts
    phases = [metrics.ticket_phase(ticket, workspace) for ticket in tickets]
    counts["developing"] = sum(1 for phase in phases if phase == "in-progress")
    counts["verifying"] = sum(1 for phase in phases if phase == "verifying")
    counts["verified"] = sum(1 for phase in phases if phase == "verified")
    counts["failed"] = sum(1 for phase in phases if phase == "failed")
    counts["blocked"] = sum(1 for phase in phases if phase == "blocked")
    retry_ids = {
        str(entry.get("id"))
        for entry in metrics.execution_tickets(workspace, "retrying")
        if isinstance(entry.get("id"), str) and entry.get("id")
    }
    for ticket, phase in zip(tickets, phases):
        if phase != "pending":
            continue
        attempts = ticket.get("implementation_attempts")
        if isinstance(attempts, int) and not isinstance(attempts, bool) and attempts > 0:
            retry_ids.add(str(ticket.get("id")))
    known = (
        counts["developing"]
        + counts["verifying"]
        + counts["verified"]
        + counts["failed"]
        + counts["blocked"]
    )
    total = len(tickets)
    if total == 0 and isinstance(implementation, dict):
        raw_total = implementation.get("total")
        if isinstance(raw_total, int) and not isinstance(raw_total, bool):
            total = max(0, raw_total)
    retrying = min(len(retry_ids), max(0, total - known))
    counts["retrying"] = retrying
    counts["pending"] = max(0, total - known - retrying)
    return counts


def _implement_flow(workspace: dict, counts: dict[str, int]) -> Flow:
    total = sum(counts.values())
    pending = counts["pending"]
    developing = counts["developing"]
    verifying = counts["verifying"]
    verified = counts["verified"]
    retrying = counts["retrying"]
    failed = counts["failed"]
    blocked = counts["blocked"]
    if total == 0:
        pending_status = "pending"
    elif pending == 0:
        pending_status = "verified"
    elif pending == total:
        pending_status = "pending"
    else:
        pending_status = "in-progress"
    if developing > 0:
        developing_status = "in-progress"
    elif total > 0 and (verifying + verified + failed + blocked) > 0:
        developing_status = "verified"
    else:
        developing_status = "pending"
    if verifying > 0:
        verifying_status = "in-progress"
    elif total > 0 and (verified + failed) > 0:
        verifying_status = "verified"
    else:
        verifying_status = "pending"
    if total > 0 and verified == total:
        verified_status = "verified"
    elif verified > 0:
        verified_status = "in-progress"
    else:
        verified_status = "pending"
    retry_status = "awaiting-approval" if retrying > 0 else "pending"
    failed_status = "needs-attention" if failed > 0 else "pending"
    blocked_status = "needs-attention" if blocked > 0 else "pending"
    return Flow(
        steps=(
            Step(f"Pending {pending}", pending_status),
            Step(f"Developing {developing}", developing_status),
            Step(f"Verifying {verifying}", verifying_status),
            Step(f"Verified {verified}", verified_status),
        ),
        branches=(
            Branch("blocked", (Step(f"Blocked {blocked}", blocked_status),)),
            Branch(
                "fail/retry",
                (
                    Step(f"Retry {retrying}", retry_status),
                    Step(f"Failed {failed}", failed_status),
                ),
            ),
        ),
    )


def _verify_flow(workspace: dict, counts: dict[str, int]) -> Flow:
    implementation = workspace.get("implementation")
    has_implementation = isinstance(implementation, dict)
    total = sum(counts.values())
    verifying = counts["verifying"]
    verified = counts["verified"]
    failed = counts["failed"]
    completed = (
        has_implementation
        and str(implementation.get("status") or "") == "completed"
    )
    awaiting = has_implementation and metrics.awaiting_confirmation(workspace)
    if total == 0:
        ticket_verifying = "pending"
    elif verifying > 0:
        ticket_verifying = "in-progress"
    elif verified == total:
        ticket_verifying = "verified"
    elif verified > 0 or failed > 0:
        ticket_verifying = "in-progress"
    else:
        ticket_verifying = "pending"
    if total > 0 and verified == total:
        ticket_verified = "verified"
    elif verified > 0:
        ticket_verified = "in-progress"
    else:
        ticket_verified = "pending"
    failed_status = "needs-attention" if failed > 0 else "pending"
    if completed or awaiting:
        final_status = "verified"
        report_status = "verified"
    elif total > 0 and verified == total:
        final_status = "in-progress"
        report_status = "pending"
    else:
        final_status = "pending"
        report_status = "pending"
    if completed:
        confirm_status = "verified"
        confirm_label = "User confirmation (confirmed)"
    elif awaiting:
        confirm_status = "awaiting-approval"
        confirm_label = "User confirmation (awaiting)"
    else:
        confirm_status = "pending"
        confirm_label = "User confirmation"
    return Flow(
        steps=(
            Step(f"Ticket verifying {verifying}", ticket_verifying),
            Step(f"Ticket verified {verified}", ticket_verified),
            Step("Final integration verify", final_status),
            Step("Implementation report", report_status),
            Step(confirm_label, confirm_status),
        ),
        branches=(
            Branch("fail", (Step(f"Ticket failed {failed}", failed_status),)),
        ),
    )


def _implement_status(workspace: dict, counts: dict[str, int]) -> str:
    implementation = workspace.get("implementation")
    if not isinstance(implementation, dict):
        return "pending"
    problems = implementation.get("problems")
    impl_status = str(implementation.get("status") or "pending")
    if impl_status == "unknown" or (
        isinstance(problems, list) and any(problems)
    ):
        return "needs-attention"
    total = sum(counts.values())
    if impl_status == "completed" or (total > 0 and counts["verified"] == total):
        return "approved"
    if metrics.has_failed_or_blocked_work(workspace) or impl_status in (
        "failed",
        "blocked",
    ):
        return "needs-attention"
    if (
        impl_status == "in-progress"
        or counts["developing"]
        or counts["verifying"]
        or counts["retrying"]
        or counts["verified"] > 0
    ):
        return "in-progress"
    return "pending"


def _verify_stage_status(workspace: dict, counts: dict[str, int]) -> str:
    implementation = workspace.get("implementation")
    if not isinstance(implementation, dict):
        return "pending"
    impl_status = str(implementation.get("status") or "pending")
    if impl_status == "completed":
        return "approved"
    if metrics.awaiting_confirmation(workspace):
        return "awaiting-approval"
    if impl_status in ("failed", "blocked") or counts["failed"] > 0:
        return "needs-attention"
    total = sum(counts.values())
    if total > 0 and counts["verified"] == total:
        return "in-progress"
    if (
        counts["verifying"]
        or counts["verified"] > 0
        or impl_status == "in-progress"
    ):
        return "in-progress"
    return "pending"


def stage_statuses(workspace: dict) -> dict[str, str]:
    stages = _stage_map(workspace)
    counts = implementation_counts(workspace)
    result = {
        stage_id: _stage_status(stages.get(stage_id))
        for stage_id in STAGES
        if stage_id not in ("implement", "verify")
    }
    result["implement"] = _implement_status(workspace, counts)
    result["verify"] = _verify_stage_status(workspace, counts)
    return result


def current_stage(workspace: dict | None) -> str:
    """Return the first unfinished workflow stage for the workspace."""
    if not isinstance(workspace, dict):
        return STAGES[0]
    statuses = stage_statuses(workspace)
    for stage_id in STAGES:
        if statuses.get(stage_id) not in DONE_STAGE_STATUSES:
            return stage_id
    return STAGES[-1]


def flow_for(workspace: dict, stage_id: str) -> Flow:
    stages = _stage_map(workspace)
    counts = implementation_counts(workspace)
    if stage_id == "requirement":
        return _requirement_flow(stages)
    if stage_id == "code-plan":
        return _code_plan_flow(stages)
    if stage_id == "specs":
        return _specs_flow(stages)
    if stage_id == "tickets":
        return _tickets_flow(stages)
    if stage_id == "final-check":
        return _final_check_flow(stages)
    if stage_id == "implement":
        return _implement_flow(workspace, counts)
    return _verify_flow(workspace, counts)
