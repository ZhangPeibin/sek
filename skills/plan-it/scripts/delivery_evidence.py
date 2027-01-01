"""Read integration evidence without changing ticket results or confirmation gates."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from planning_common import SENSITIVE_EVIDENCE, section


class InvalidReport(ValueError):
    """The report cannot safely supply integration details."""


class ConflictingReport(InvalidReport):
    """Recorded outcomes disagree."""


def _bullets(text: str) -> list[str]:
    items = []
    for line in text.splitlines():
        if not line.strip() or line == "- None.":
            continue
        if not line.startswith("- ") or not line[2:].strip():
            raise InvalidReport
        items.append(line[2:].strip())
    return items


def _checks(text: str) -> dict[str, list[str]]:
    parts = re.split(r"^### (.+)$", section(text, "Verification"), flags=re.M)
    if parts[0].strip() or parts[1::2] != ["Passed", "Failed", "Not Run"]:
        raise InvalidReport
    outcomes = {}
    seen = {}
    for heading, body in zip(parts[1::2], parts[2::2], strict=True):
        checks = []
        for item in _bullets(body):
            # Legacy reports also list individual tickets and their resolved retries.
            if re.match(r"^T\d{3}\s+(?:—|首轮.*重试.*通过)", item):
                continue
            command = re.split(r": |：", item, maxsplit=1)[0].strip("` ")
            if seen.setdefault(command, heading) != heading:
                raise ConflictingReport
            checks.append(item)
        outcomes[heading] = checks
    return outcomes


def _legacy_action(failed: list[str], blockers: str, tickets: dict) -> tuple[str, str]:
    """Only associate a repair with ticket IDs explicitly cited in failed checks."""
    repair = re.search(r"需修复([^，。]+)", blockers)
    if not repair:
        return "", ""
    affected = dict.fromkeys(re.findall(r"\bT\d{3}\b", " ".join(failed)))
    if affected and affected.keys() <= tickets.keys() and "重新验证" in blockers:
        return repair[1], "修复 " + "、".join(affected) + " 后重新集成验证"
    return repair[1], ""


def _details(text: str, summary: dict, state: dict) -> dict:
    if not text.startswith("# Implementation Report\n") or any(
        text.splitlines().count(f"## {heading}") != 1 for heading in ("Status", "Verification")
    ):
        raise InvalidReport
    fields = {}
    for item in _bullets(section(text, "Status")):
        name, sep, value = item.partition(": ")
        if not sep or name in fields or not value.strip():
            raise InvalidReport
        fields[name] = value
    overall = fields.get("Overall status", "").strip("`")
    if overall not in ("in-progress", "completed", "failed"):
        raise InvalidReport
    outcomes = _checks(text)
    failed = outcomes["Failed"]
    skipped = outcomes["Not Run"]
    blockers = "  ".join(_bullets(section(text, "Blockers and Conflicts")))
    if overall == "completed" and summary["confirmation"] != "confirmed":
        raise ConflictingReport
    if (overall == "failed") != (summary["integration"] == "failed"):
        raise ConflictingReport
    # A legacy "Not Run" list also covers optional external work, such as publication.
    incomplete = skipped and state.get("integration_report_sha256")
    if overall != "failed" and (failed or blockers or incomplete):
        raise ConflictingReport

    result = {"report": "generated"}
    if fields.get("Integration verifier"):
        result["integration_actor"] = fields["Integration verifier"]
    if overall == "failed":
        if summary["awaiting_confirmation"] or fields.get("Confirmation") == "confirmed":
            raise ConflictingReport
        if (fields.get("Confirmation") == "unavailable"
                or "不进入完成确认" in section(text, "Next Step")):
            result["confirmation"] = "not-entered"
    elif summary["integration"] == "pending" and state.get("report_sha256"):
        # Successful report written, but the coordinator has not presented it yet.
        result.update(integration="passed", confirmation="not-entered")

    reason, action = _legacy_action(failed, blockers, state["tickets"])
    if overall == "failed":
        cause = next(iter(failed or skipped), blockers)
        result["integration_reason"] = reason or cause.removeprefix("aggregate diff review: ")
    next_step = section(text, "Next Step").strip()
    if "不进入完成确认" in next_step:
        next_step = ""
    action = fields.get("Next step") or action or " ".join(next_step.splitlines())
    if action:
        result["integration_next"] = action
    labels = {"Passed": "通过", "Failed": "失败", "Not Run": "未运行"}
    details = [f"{labels[key]} {item.removeprefix(labels[key])}" for key, items in outcomes.items()
               for item in items]
    if blockers:
        details.append("阻塞 " + blockers)
    if action:
        details.append("下一步 " + action)
    result["integration_checks"] = "  ".join(details)
    return result


def read_delivery(workspace: Path, summary: dict, state: dict) -> dict:
    """Prefer current, digest-bound evidence. Accept explicit legacy report facts."""
    path = workspace / "reports" / "implementation-report.md"
    if not summary["total"] or summary["verified"] != summary["total"]:
        return {}
    if "integration_report_sha256" in state and state["integration_report_sha256"] is None:
        return {"report": "unavailable"} if summary["integration"] == "failed" else {}
    try:
        if path.parent.is_symlink() or path.is_symlink():
            raise InvalidReport
        digests = [state[key] for key in ("integration_report_sha256", "report_sha256") if key in state]
        if not path.exists() and not digests:
            return {}
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise InvalidReport
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if any(expected != digest for expected in digests):
            raise ConflictingReport
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if not text.replace("\n", "").isprintable() or SENSITIVE_EVIDENCE.search(text):
            raise InvalidReport
        owners = re.findall(r"^\*\*Workspace:\*\* (.*)$", text, re.M)
        if owners and owners != [f"`.sek/planning/{workspace.name}/`"]:
            raise ConflictingReport
        return _details(text, summary, state)
    except ConflictingReport:
        issue = "conflict"
    except (InvalidReport, OSError, UnicodeDecodeError):
        issue = "unavailable"
    result = {"report": issue}
    if summary["integration"] == "passed":
        result.update(integration="unknown", confirmation="unknown")
    return result
