"""Pure workflow stage and sub-flow state derivation for the TUI Workflow view."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from . import graph, metrics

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

FEATURE_RECORD = re.compile(r"(?:^|/)(F\d+)\.md$")

DONE_STAGE_STATUSES = ("approved", "verified")


@dataclass(frozen=True)
class Step:
    label: str
    status: str
    by: str = ""


@dataclass(frozen=True)
class ImplementRow:
    ticket_id: str
    steps: tuple[Step, ...]
    implemented_by: str = ""
    verified_by: str = ""


@dataclass(frozen=True)
class Flow:
    steps: tuple[Step, ...]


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
            Step("Collect source", "verified" if source_done else "pending"),
            Step(
                "Write brief",
                "verified" if "requirement-brief.md" in artifacts else "pending",
            ),
            Step("Checks", _check_status(stage)),
            Step("Verify", _verify_status(stage)),
            Step("Approve", _approval_status(stage)),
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
            Step("Read brief", "verified" if requirement_done else "pending"),
            Step("Write plan", "verified" if "code-plan.md" in artifacts else "pending"),
            Step("Checks", _check_status(stage)),
            Step("Verify", _verify_status(stage)),
        )
    )


def _ticket_order(workspace: dict) -> list[dict]:
    tickets = metrics.workspace_tickets(workspace)
    by_id = {
        str(ticket.get("id")): ticket
        for ticket in tickets
        if isinstance(ticket.get("id"), str) and ticket.get("id")
    }
    ordered: list[str] = []
    layout = graph.build_graph(workspace)
    for level in layout.levels:
        for ticket in level:
            ticket_id = str(ticket.get("id") or "")
            if ticket_id in by_id and ticket_id not in ordered:
                ordered.append(ticket_id)
    for ticket_id in by_id:
        if ticket_id not in ordered:
            ordered.append(ticket_id)
    return [by_id[ticket_id] for ticket_id in ordered]


def _ticket_phase_status(phase: str) -> str:
    if phase in ("verified", "done", "completed"):
        return "verified"
    if phase in ("in-progress", "verifying"):
        return "in-progress"
    if phase in ("failed", "blocked", "unknown"):
        return "needs-attention"
    return "pending"


def feature_nodes(workspace: dict) -> list[Step]:
    raw_features = workspace.get("features")
    features = raw_features if isinstance(raw_features, list) else []
    stages = _stage_map(workspace)
    stage = stages.get("specs") or {}
    records, _ = _verification(stage)
    verdicts: dict[str, str] = {}
    for record in records:
        match = FEATURE_RECORD.search(str(record.get("path") or ""))
        if match is not None:
            verdicts[match.group(1)] = str(record.get("verdict") or "")
    artifacts = _artifacts(stage)
    stale = bool(stage.get("stale"))
    steps: list[Step] = []
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(feature.get("id"), str):
            continue
        feature_id = feature["id"]
        title = str(feature.get("title") or "").strip()
        verdict = verdicts.get(feature_id)
        has_artifact = any(
            item == f"specs/{feature_id}.md"
            or item.startswith(f"specs/{feature_id}-")
            for item in artifacts
        )
        if (verdict and verdict != "pass") or (stale and (verdict or has_artifact)):
            status = "needs-attention"
        elif verdict == "pass":
            status = "verified"
        elif feature.get("spec_ready") is True or has_artifact:
            status = "in-progress"
        else:
            status = "pending"
        steps.append(Step(f"{feature_id} {title}".strip(), status))
    return steps


def ticket_nodes(workspace: dict) -> list[Step]:
    steps: list[Step] = []
    for ticket in _ticket_order(workspace):
        ticket_id = str(ticket.get("id") or "")
        title = str(ticket.get("title") or "").strip()
        phase = metrics.ticket_phase(ticket, workspace)
        steps.append(
            Step(f"{ticket_id} {title}".strip(), _ticket_phase_status(phase))
        )
    return steps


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
            Step("Inventory", inventory),
            Step("Reviewers", reviewers),
            Step("Write report", "verified" if report_written else "pending"),
            Step("Approve", _approval_status(stage)),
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


def _pending_attempts(ticket: dict) -> int:
    attempts = ticket.get("implementation_attempts")
    if isinstance(attempts, int) and not isinstance(attempts, bool) and attempts > 0:
        return attempts
    return 0


def _agent_text(value: object) -> str:
    return value.strip() if isinstance(value, str) and value.strip() else ""


@dataclass(frozen=True)
class Role:
    label: str
    duty: str
    actor: str = ""
    status: str = ""
    checks: str = ""
    review_target: str = ""
    verification_ticket: str = ""


_PLANNING_DUTIES = {
    "requirement": ("编写需求简报", "独立审查需求与原始输入"),
    "code-plan": ("编写功能边界与依赖", "独立审查需求覆盖与依赖"),
    "specs": ("编写规格与验收标准", "独立审查规格与功能边界"),
    "tickets": ("拆分工单和依赖", "独立审查工单与验收覆盖"),
    "final-check": ("汇总一致性报告", "核对覆盖、矛盾与范围"),
}


def _planning_roles(workspace: dict, key: str) -> list[Role]:
    stage = _stage_map(workspace).get(key, {})
    author, reviewer = _PLANNING_DUTIES[key]
    writer = _agent_text(stage.get("written_by"))
    checker = _agent_text(stage.get("checked_by"))
    shared = "工作区 " if workspace.get("selected_feature") else ""
    roles = [Role(shared + "编写者", author, writer, "已编写" if writer else "",
                  _agent_text(stage.get("written_check")))]
    records, problems = _verification(stage)
    feature = (workspace.get("selected_feature") or {}).get("id")
    per_feature = key in ("specs", "tickets")
    # A stage-wide actor cannot identify several independent feature reviews.
    if checker and per_feature and (len(metrics.feature_choices(workspace)) > 1 or len(records) > 1):
        roles.append(Role("工作区 审查者", reviewer, checker))
        checker = ""
    for record in records:
        path = _agent_text(record.get("path"))
        match = FEATURE_RECORD.search(path)
        owner = match[1] if match else ""
        if per_feature and (not owner or (feature and owner != feature)):
            continue
        if record.get("stage", key) != key or (per_feature and record.get("feature", owner) != owner):
            continue
        label = (owner + " " if owner else shared) + "审查者"
        verifier = _agent_text(record.get("verifier"))
        if verifier.lower() == "subagent (fresh)":
            verifier = ""
        verdict = _agent_text(record.get("verdict"))
        result = {"pass": "通过", "fix": "需修复", "escalate": "需决策"}.get(verdict, "")
        if verdict == "pass" and any(p.startswith(path + ":") for p in problems):
            result = "记录不可用"
        checks = _agent_text(record.get("checked"))
        findings = _agent_text(record.get("findings"))
        if findings and findings.lower() not in ("none", "none."):
            checks += "  " + findings
        roles.append(Role(label, reviewer, verifier or checker, result, checks))
    if len(roles) == 1:
        roles.append(Role(shared + "审查者", reviewer, checker))
    return roles


_REVIEW_RESULTS = {"passed": "通过", "failed": "失败", "not-entered": "未进入"}


def _attempt_roles(label: str, duty: str, attempts: list[dict]) -> list[Role]:
    rows = []
    for index, attempt in enumerate(attempts, 1):
        note = _agent_text(attempt.get("note"))
        followup = _agent_text(attempt.get("next_step"))
        if followup:
            note = (note or "未记录") + "  下一步 " + followup
        suffix = f" 第{index}次" if len(attempts) > 1 else ""
        if suffix and index == len(attempts):
            suffix += " 最新"
        rows.append(Role(label + suffix, duty, _agent_text(attempt.get("actor")),
                         _REVIEW_RESULTS.get(attempt.get("status"), ""), note))
    return rows or [Role(label, duty)]


def _workspace_reviews(workspace: dict) -> list[Role]:
    implementation = workspace.get("implementation") or {}
    status = _agent_text(implementation.get("integration"))
    conflict = implementation.get("report") == "conflict"
    rows = [Role("工作区 集成验证者", "整体检查与跨工单审查",
                 _agent_text(implementation.get("integration_actor")),
                 "记录冲突" if conflict else _REVIEW_RESULTS.get(status, ""),
                 _agent_text(implementation.get("integration_checks")),
                 "failed" if conflict or status == "failed" else "integration")]
    tickets = {t["id"] for t in metrics.workspace_tickets(workspace)}
    for reviewer in implementation.get("reviewers", []):
        ticket = reviewer["ticket"]
        if ticket is not None and ticket not in tickets:
            continue
        label = (ticket or "工作区") + " " + reviewer["name"]
        rows.extend(_attempt_roles(label, reviewer["duty"], reviewer["attempts"]))
        if reviewer["attempts"] and reviewer["attempts"][-1]["status"] == "failed":
            rows[-1] = replace(rows[-1], review_target="failed")
    return rows


def review_position(workspace: dict, ticket_id: str | None = None) -> tuple[str, int]:
    """Prioritize current problems over older attempts for the selected scope."""
    if not metrics.uses_implementation(workspace):
        stage = delivery_stage(workspace)
        if stage not in _PLANNING_DUTIES:
            stage = "final-check"
        roles = stage_roles(workspace, stage)
        problem = next((i for i, role in enumerate(roles)
                        if role.status in ("需修复", "需决策", "记录不可用")), 1)
        return stage, problem
    roles = stage_roles(workspace, "verify")
    if ticket_id:
        for index in reversed(range(len(roles))):
            if roles[index].verification_ticket == ticket_id:
                return "verify", index
    for target in ("failed", "verifying", "integration"):
        for index, role in enumerate(roles):
            if role.review_target == target:
                return "verify", index
    return "verify", 0


def ticket_verifications(ticket: dict, history: bool = True) -> list[Role]:
    """Keep the verdict, actor and checks of each attempt together."""
    key = ticket["id"]
    label, duty = key + " 验证者", "独立核对验收标准"
    phase = _agent_text(ticket.get("implementation"))
    status = {"verified": "通过", "failed": "失败", "verifying": "验证中"}.get(phase, "")
    actor = _agent_text(ticket.get("verified_by"))
    note = _agent_text(ticket.get("implementation_note")) if phase in ("verified", "failed") else ""
    attempts = ticket.get("verification_attempts") if history else None
    roles = []
    if attempts:
        roles = [replace(role, verification_ticket=key) for role in _attempt_roles(label, duty, attempts)]
        latest = roles[-1]
        if ticket.get("verification_conflict") or (phase in ("verified", "failed") and latest.status != status):
            roles[-1] = Role(latest.label, duty, status="记录冲突", review_target="failed",
                             verification_ticket=key)
            return roles
        if phase in ("verified", "failed"):
            roles[-1] = replace(latest, actor=latest.actor or actor, checks=latest.checks or note,
                                review_target=phase)
        if phase != "verifying":
            return roles
    if ticket.get("verification_conflict"):
        status, phase, note = "记录冲突", "failed", ""
    roles.append(Role(label, duty, actor, status, note, phase, key))
    return roles


def stage_roles(workspace: dict, key: str) -> list[Role]:
    """Keep configured duties visible even before the first execution record."""
    if key in _PLANNING_DUTIES:
        return _planning_roles(workspace, key)
    roles = []
    for ticket in metrics.workspace_tickets(workspace):
        prefix = ticket["id"] + " "
        phase = _agent_text(ticket.get("implementation"))
        builder = _agent_text(ticket.get("implemented_by"))
        check = _agent_text(ticket.get("implementation_check"))
        if key == "implement":
            status = {"in-progress": "实施中", "blocked": "阻塞"}.get(phase, "")
            if check and phase in ("verifying", "verified", "failed"):
                status = "已交接"
            roles.append(Role(prefix + "实施者", "实现工单并执行针对性检查", builder, status, check))
        roles.extend(ticket_verifications(ticket, history=key == "verify"))
    if key == "verify":
        roles.extend(_workspace_reviews(workspace))
    return roles


def implement_rows(workspace: dict) -> list[ImplementRow]:
    uses_implementation = metrics.uses_implementation(workspace)
    rows: list[ImplementRow] = []
    for ticket in _ticket_order(workspace):
        ticket_id = str(ticket.get("id") or "")
        phase = metrics.ticket_phase(ticket, workspace) if uses_implementation else "pending"
        if phase == "unknown":
            steps = (Step("Unknown", "needs-attention"),)
        elif phase == "in-progress":
            steps = (
                Step("Pending", "verified"),
                Step("Developing", "in-progress"),
                Step("Verifying", "pending"),
                Step("Verified", "pending"),
            )
        elif phase == "verifying":
            steps = (
                Step("Pending", "verified"),
                Step("Developing", "verified"),
                Step("Verifying", "in-progress"),
                Step("Verified", "pending"),
            )
        elif phase == "verified":
            steps = (
                Step("Pending", "verified"),
                Step("Developing", "verified"),
                Step("Verifying", "verified"),
                Step("Verified", "verified"),
            )
        elif phase == "failed":
            steps = (
                Step("Pending", "verified"),
                Step("Developing", "verified"),
                Step("Verifying", "verified"),
                Step("Failed", "needs-attention"),
            )
        elif phase == "blocked":
            steps = (
                Step("Pending", "verified"),
                Step("Developing", "verified"),
                Step("Verifying", "verified"),
                Step("Blocked", "needs-attention"),
            )
        elif _pending_attempts(ticket) > 0:
            steps = (
                Step("Retry", "awaiting-approval"),
                Step("Developing", "pending"),
                Step("Verifying", "pending"),
                Step("Verified", "pending"),
            )
        else:
            steps = (
                Step("Pending", "pending"),
                Step("Developing", "pending"),
                Step("Verifying", "pending"),
                Step("Verified", "pending"),
            )
        rows.append(
            ImplementRow(
                ticket_id,
                steps,
                implemented_by=_agent_text(ticket.get("implemented_by")),
                verified_by=_agent_text(ticket.get("verified_by")),
            )
        )
    return rows


def _delivery_steps(workspace: dict) -> tuple[str, str, str]:
    implementation = workspace.get("implementation")
    if not isinstance(implementation, dict):
        return "pending", "pending", "pending"
    integration = implementation.get("integration")
    confirmation = implementation.get("confirmation")
    if integration is None:
        # Older status scripts only supplied the overall state and awaiting flag.
        if implementation.get("status") == "completed":
            return "verified", "verified", "verified"
        if metrics.awaiting_confirmation(workspace):
            return "verified", "verified", "awaiting-approval"
        counts = implementation_counts(workspace)
        if counts["verified"] and counts["verified"] == sum(counts.values()):
            return "in-progress", "pending", "pending"
    if integration == "passed":
        confirm = {
            "confirmed": "verified",
            "awaiting": "awaiting-approval",
            "unconfirmed": "pending",
            "not-entered": "pending",
        }.get(confirmation, "needs-attention")
        return "verified", "verified", confirm
    if integration in ("failed", "unknown"):
        report = {"generated": "verified", "unavailable": "needs-attention",
                  "conflict": "needs-attention"}.get(implementation.get("report"), "pending")
        return "needs-attention", report, "pending"
    return "pending", "pending", "pending"


def verify_sections(workspace: dict) -> tuple[list[Step], list[Step]]:
    results: list[Step] = []
    has_implementation = metrics.uses_implementation(workspace)
    for ticket in _ticket_order(workspace):
        ticket_id = str(ticket.get("id") or "")
        phase = metrics.ticket_phase(ticket, workspace) if has_implementation else "pending"
        label = metrics.IMPLEMENTATION_LABELS.get(phase, "Unknown")
        verified_by = _agent_text(ticket.get("verified_by"))
        results.append(
            Step(f"{ticket_id} {label}", _ticket_phase_status(phase), verified_by)
        )
    final_status, report_status, confirm_status = _delivery_steps(workspace)
    final = [
        Step("Final verify", final_status),
        Step("Report", report_status),
        Step("Confirm", confirm_status),
    ]
    return results, final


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
    if any(ticket.get("verification_conflict") for ticket in metrics.workspace_tickets(workspace)):
        return "needs-attention"
    final, _, confirm = _delivery_steps(workspace)
    if "needs-attention" in (final, confirm):
        return "needs-attention"
    if confirm == "verified":
        return "approved"
    if confirm == "awaiting-approval":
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


def _unique_join(values: list[str]) -> str:
    seen: list[str] = []
    for value in values:
        text = value.strip()
        if text and text not in seen:
            seen.append(text)
    return " · ".join(seen)


def stage_actors(workspace: dict) -> dict[str, tuple[str, str]]:
    """Return per-stage (written_by, checked_by) labels for the flowchart."""
    stages = _stage_map(workspace)
    tickets = metrics.workspace_tickets(workspace)
    implemented = _unique_join(
        [str(ticket.get("implemented_by") or "") for ticket in tickets]
    )
    verified = _unique_join(
        [str(ticket.get("verified_by") or "") for ticket in tickets]
    )
    actors: dict[str, tuple[str, str]] = {}
    for stage_id in STAGES:
        if stage_id in ("implement", "verify"):
            actors[stage_id] = (implemented, verified)
            continue
        stage = stages.get(stage_id) or {}
        written = str(stage.get("written_by") or "").strip()
        checked = str(stage.get("checked_by") or "").strip()
        if not checked:
            records, _ = _verification(stage)
            checked = _unique_join(
                [str(record.get("verifier") or "") for record in records]
            )
        actors[stage_id] = (written, checked)
    return actors


def delivery_stage(workspace: dict) -> str:
    """Locate delivery beyond the planning script's final 'done' marker."""
    progress = metrics.implementation_progress(workspace)
    if progress is not None:
        verified, total = progress
        implementation = workspace["implementation"]
        if (implementation.get("integration") in ("failed", "passed")
                or metrics.awaiting_confirmation(workspace)
                or implementation.get("status") == "completed"
                or (total > 0 and verified == total)):
            return "verify"
        return "implement"
    current = workspace.get("current_stage")
    if current in STAGES:
        return current
    if current == "done":
        return "implement"
    stages = _stage_map(workspace)
    return next((key for key in STAGES if _stage_status(stages.get(key)) not in DONE_STAGE_STATUSES),
                "implement")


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



def flow_for(workspace: dict, stage_id: str) -> Flow:
    stages = _stage_map(workspace)
    if stage_id == "requirement":
        return _requirement_flow(stages)
    if stage_id == "code-plan":
        return _code_plan_flow(stages)
    if stage_id == "final-check":
        return _final_check_flow(stages)
    raise ValueError(f"no fixed flow for stage {stage_id!r}")
