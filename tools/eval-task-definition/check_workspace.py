#!/usr/bin/env python3
"""Deterministic checks for a task-definition planning workspace.

The script answers the mechanical half of the evaluation: did the run create
the required artifacts, keep the IDs traceable, keep the graphs acyclic, keep
implementation paths out of Specs and Tickets, and leave product code alone.

The judgement half lives in rubric.md and is graded by an independent agent.

Usage:
    python3 check_workspace.py WORKSPACE [--run-dir DIR] [--fixture DIR]
    python3 check_workspace.py --run-dir DIR [--fixture DIR]
    python3 check_workspace.py --self-test

Exit codes: 0 clean or warnings only, 1 errors, 2 usage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

FEATURE_ID = re.compile(r"\bF\d{3}\b")
TICKET_ID = re.compile(r"\bT\d{3}\b")
AC_ID = re.compile(r"\bAC-\d{2,}\b")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.M)
DEPENDENCY = re.compile(
    r"(F\d{3})\s*(?:──+>|--+>|->|=>|→)\s*(F\d{3})"
    r"|(F\d{3})\s+depends on\s+(F\d{3})"
)
FENCE = re.compile(r"```([\w+-]*)\n(.*?)```", re.S)

BRIEF_SECTIONS = [
    "Problem",
    "Business Goal",
    "Actors",
    "Known Requirements",
    "Business Constraints",
    "Confirmed Decisions",
    "Assumptions",
    "Open Questions",
    "Acceptance Expectations",
]
PLAN_SECTIONS = [
    "Goal",
    "Feature List",
    "Feature Dependencies",
    "Suggested Order",
    "Global Constraints",
    "Open Questions",
]
SPEC_SECTIONS = [
    "Problem",
    "Goal",
    "Scope",
    "Out of Scope",
    "User Stories",
    "Functional Requirements",
    "Business Rules",
    "Error Handling",
    "Edge Cases",
    "Acceptance Criteria",
    "Testing Decisions",
    "Dependencies",
    "Open Questions",
]
TICKET_SECTIONS = [
    "What to Build",
    "Scope",
    "Out of Scope",
    "Requirements",
    "Blocked by",
    "Implementation Guidance",
    "Testing Strategy",
    "Acceptance Criteria",
    "Completion Criteria",
]

SOURCE_PATH = re.compile(
    r"(?<![\w`/])(?:src|lib|app|cmd|pkg|internal|test|tests|migrations|scripts|rules|docs|config)/[\w./-]+"
)
SOURCE_FILE = re.compile(
    r"`?[\w./-]+\.(?:py|go|rs|ts|tsx|js|jsx|dart|sql|json|ya?ml|toml|sh|rb|java|kt|swift|c|cc|cpp|h)\b"
)
PLANNING_REF = re.compile(
    r"`?(?:specs/|tickets/|reports/|metadata/|code-plan\.md|requirement-brief\.md)"
)
SOURCE_LANGS = {
    "python", "py", "go", "rust", "rs", "ts", "tsx", "js", "jsx",
    "dart", "sql", "json", "yaml", "yml", "toml", "sh", "bash",
    "java", "kotlin", "kt", "swift", "c", "cpp",
}


class Result:
    def __init__(self) -> None:
        self.findings: list[dict[str, str]] = []

    def error(self, code: str, where: str, message: str) -> None:
        self.findings.append(
            {"level": "error", "code": code, "where": str(where), "message": message}
        )

    def warning(self, code: str, where: str, message: str) -> None:
        self.findings.append(
            {"level": "warning", "code": code, "where": str(where), "message": message}
        )

    @property
    def errors(self) -> list[dict[str, str]]:
        return [f for f in self.findings if f["level"] == "error"]

    @property
    def warnings(self) -> list[dict[str, str]]:
        return [f for f in self.findings if f["level"] == "warning"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_inline_list(value: str) -> list[str]:
    inner = value.strip()
    if inner.startswith("[") and inner.endswith("]"):
        inner = inner[1:-1]
    return [unquote(item.strip()) for item in inner.split(",") if item.strip()]


def parse_metadata(text: str) -> dict:
    """Parse the workflow state file.

    Supports the current state schema, where `stages` point at `approvals`
    entries by id, and the older flat schema, where an approval names one
    artifact directly.
    """
    data: dict = {"stages": {}, "approvals": [], "merged": [], "mode_changes": []}

    for key in ["mode", "stage", "development_ready"]:
        match = re.search(rf"^{key}:\s*(.+)$", text, re.M)
        if match:
            data[key] = unquote(match.group(1))

    stages_block = re.search(r"^stages:\s*$(.*?)(?=^\S|\Z)", text, re.M | re.S)
    if stages_block:
        current_stage: dict | None = None
        for line in stages_block.group(1).splitlines():
            match = re.match(r"^  ([A-Za-z][\w-]*):\s*$", line)
            if match:
                current_stage = {"status": "", "artifacts": [], "approval_ids": []}
                data["stages"][match.group(1)] = current_stage
                continue
            if current_stage is None:
                continue
            match = re.match(r"^    (\w+):\s*(.*)$", line)
            if match:
                key, value = match.group(1), unquote(match.group(2))
                if key == "artifacts":
                    current_stage["artifacts"] = (
                        parse_inline_list(value) if value.startswith("[") else ([value] if value else [])
                    )
                elif key == "approval_id":
                    current_stage["approval_ids"] = [value]
                elif key == "approval_ids":
                    current_stage["approval_ids"] = parse_inline_list(value)
                else:
                    current_stage[key] = value
                continue
            match = re.match(r"^      -\s+(.+)$", line)
            if match:
                current_stage["artifacts"].append(unquote(match.group(1)))

    approvals_block = re.search(r"^approvals:\s*$(.*?)(?=^\S|\Z)", text, re.M | re.S)
    if approvals_block:
        for raw_entry in re.split(r"(?m)^  - ", approvals_block.group(1))[1:]:
            entry: dict = {"artifacts": []}
            first = raw_entry.splitlines()[0]
            match = re.match(r"id:\s*(.+)$", first)
            if match:
                entry["id"] = unquote(match.group(1))
            for line in raw_entry.splitlines()[1:]:
                match = re.match(r"^    (\w+):\s*(.*)$", line)
                if match:
                    key, value = match.group(1), unquote(match.group(2))
                    if key == "artifacts":
                        if value.startswith("["):
                            entry["artifacts"] = parse_inline_list(value)
                        elif value:
                            entry["artifacts"] = [value]
                    else:
                        entry[key] = value
                    continue
                match = re.match(r"^      -\s+artifact:\s*(.+)$", line)
                if match:
                    entry["artifacts"].append({"artifact": unquote(match.group(1)), "sha256": ""})
                    continue
                match = re.match(r"^        sha256:\s*(.+)$", line)
                if match and entry["artifacts"]:
                    entry["artifacts"][-1]["sha256"] = unquote(match.group(1))
            if entry.get("artifact"):
                entry["artifacts"].append(
                    {"artifact": entry["artifact"], "sha256": entry.get("sha256", "")}
                )
            data["approvals"].append(entry)

    merged_block = re.search(r"^merged:\s*(.+)$", text, re.M)
    if merged_block:
        data["merged"] = parse_inline_list(merged_block.group(1))

    order = [
        "requirement",
        "code-planning",
        "spec-definition",
        "ticket-breakdown",
        "consistency-check",
    ]
    stage = str(data.get("stage", ""))
    for name in order:
        if data["stages"].get(name, {}).get("status") == "approved":
            stage = name
    if str(data.get("development_ready", "")).lower() in {"true", "yes"}:
        stage = "development-ready"
    data["stage"] = stage
    return data


def parse_expected(text: str) -> dict[str, int]:
    match = re.search(r"^expected:\s*$(.*?)(?=^\S|\Z)", text, re.M | re.S)
    if not match:
        return {}
    values: dict[str, int] = {}
    for key, number in re.findall(r"^\s+(\w+):\s*(\d+)\s*$", match.group(1), re.M):
        values[key] = int(number)
    return values


def sections(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    matches = list(HEADING.finditer(text))
    for index, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        found.setdefault(title, text[start:end])
    return found


def section(text: str, title: str) -> str:
    for key, value in sections(text).items():
        if key.lower() == title.lower():
            return value
    return ""


def has_section(text: str, title: str) -> bool:
    return any(key.lower() == title.lower() for key in sections(text))


def count_open_questions(text: str) -> int:
    body = section(text, "Open Questions")
    count = 0
    for line in body.splitlines():
        stripped = line.strip()
        match = re.match(r"^(?:[-*]|\d+[.)])\s+(.*)$", stripped)
        if not match:
            continue
        content = match.group(1).strip()
        if content.lower().strip(".") in {"", "none"}:
            continue
        count += 1
    return count


def parse_feature_table(plan: str) -> list[dict[str, str]]:
    features: list[dict[str, str]] = []
    for line in plan.splitlines():
        match = re.match(r"^\|\s*(F\d{3})\s*\|\s*([^|]*)\|", line)
        if match:
            features.append({"id": match.group(1), "name": match.group(2).strip()})
    return features


def parse_dependencies(plan: str) -> list[tuple[str, str]]:
    body = section(plan, "Feature Dependencies")
    if not body:
        body = plan
    edges: list[tuple[str, str]] = []
    for match in DEPENDENCY.finditer(body):
        if match.group(1) and match.group(2):
            edges.append((match.group(1), match.group(2)))
        elif match.group(3) and match.group(4):
            # "F003 depends on F001" means F001 blocks F003.
            edges.append((match.group(4), match.group(3)))
    return edges


def has_cycle(nodes: list[str], edges: list[tuple[str, str]]) -> bool:
    adjacency: dict[str, set[str]] = {node: set() for node in nodes}
    indegree: dict[str, int] = {node: 0 for node in nodes}
    for left, right in edges:
        if left in adjacency and right in adjacency and right not in adjacency[left]:
            adjacency[left].add(right)
            indegree[right] += 1
    queue = [node for node in nodes if indegree[node] == 0]
    seen = 0
    while queue:
        node = queue.pop()
        seen += 1
        for neighbour in adjacency[node]:
            indegree[neighbour] -= 1
            if indegree[neighbour] == 0:
                queue.append(neighbour)
    return seen != len(nodes)


def extract_ac_ids(text: str) -> set[str]:
    ids = set(AC_ID.findall(text))
    for match in re.finditer(r"AC-(\d{2,})[`\s]*(?:-|–|—|to|through)[`\s]*(?:AC-)?(\d{2,})", text):
        start, end = int(match.group(1)), int(match.group(2))
        if 0 < end - start <= 50:
            ids |= {f"AC-{number:02d}" for number in range(start, end + 1)}
    return ids


def parse_specs(specs_dir: Path) -> dict[str, dict]:
    specs: dict[str, dict] = {}
    for path in sorted(specs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        name_match = re.match(r"^(F\d{3})-", path.name)
        heading_match = re.search(r"^#\s+Feature Spec\s+(F\d{3})\b", text, re.M)
        feature = (heading_match.group(1) if heading_match else None) or (
            name_match.group(1) if name_match else None
        )
        if feature is None:
            specs[path.name] = {"path": path, "feature": None, "acs": set(), "text": text}
            continue
        acs = {
            f"AC-{num}"
            for num in re.findall(r"\*\*AC-(\d{2,})\*\*", text)
            or re.findall(r"\bAC-(\d{2,})\b", text)
        }
        specs[path.name] = {
            "path": path,
            "feature": feature,
            "acs": acs,
            "text": text,
        }
    return specs


def parse_tickets(tickets_dir: Path) -> dict[str, dict]:
    tickets: dict[str, dict] = {}
    for path in sorted(tickets_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        name_match = re.match(r"^(T\d{3})-", path.name)
        heading_match = re.search(r"^#\s+(T\d{3})\b", text, re.M)
        ticket_id = (heading_match.group(1) if heading_match else None) or (
            name_match.group(1) if name_match else None
        )
        parent = re.search(r"\*\*Parent Feature:\*\*\s*(F\d{3})", text)
        spec_ref = re.search(r"\*\*Spec:\*\*\s*`?specs/(F\d{3})-", text)
        requirements = section(text, "Requirements")
        acs = extract_ac_ids(requirements) if requirements else extract_ac_ids(text)
        blocked_body = section(text, "Blocked by")
        blocked: set[str] = set()
        if blocked_body:
            for line in blocked_body.splitlines():
                stripped = line.strip().lstrip("-* ").strip()
                if not stripped or stripped.lower().startswith("none"):
                    continue
                match = re.match(r"^(T\d{3})\b", stripped)
                if match:
                    blocked.add(match.group(1))
        tickets[path.name] = {
            "path": path,
            "id": ticket_id,
            "parent": parent.group(1) if parent else None,
            "spec": spec_ref.group(1) if spec_ref else None,
            "acs": acs,
            "blocked": blocked,
            "text": text,
        }
    return tickets


def check_content(result: Result, label: str, text: str) -> None:
    for fence in FENCE.finditer(text):
        language = fence.group(1).strip().lower()
        where = f"{label} (fenced block)"
        if language in SOURCE_LANGS:
            result.error(
                "D-content-code",
                where,
                f"Specs and Tickets must not contain code snippets; found a {language} block.",
            )
        elif language and language != "text":
            result.warning(
                "D-content-fence",
                where,
                f"Unexpected fenced block language: {language}.",
            )
    for line_number, line in enumerate(text.splitlines(), start=1):
        where = f"{label}:{line_number}"
        for match in SOURCE_PATH.finditer(line):
            if PLANNING_REF.search(match.group(0)):
                continue
            result.error(
                "D-content-path",
                where,
                f"File path is not allowed: {match.group(0)}.",
            )
        for match in SOURCE_FILE.finditer(line):
            if PLANNING_REF.search(match.group(0)):
                continue
            if "://" in line and line.rfind("://", 0, match.start()) != -1:
                continue
            result.error(
                "D-content-path",
                where,
                f"Source file name is not allowed: {match.group(0)}.",
            )


def find_workspace(run_dir: Path) -> Path | None:
    planning = run_dir / "project" / ".sek" / "planning"
    if not planning.is_dir():
        return None
    candidates = [path for path in planning.iterdir() if path.is_dir()]
    if len(candidates) != 1:
        return None
    return candidates[0]


def check_workspace(
    workspace: Path,
    run_dir: Path | None = None,
    fixture: Path | None = None,
    full: bool = False,
) -> dict:
    result = Result()
    workspace = workspace.resolve()
    run_dir = run_dir.resolve() if run_dir else None

    brief_path = workspace / "requirement-brief.md"
    plan_path = workspace / "code-plan.md"
    specs_dir = workspace / "specs"
    tickets_dir = workspace / "tickets"
    metadata_path = workspace / "metadata" / "workflow.yaml"
    report_path = workspace / "reports" / "consistency-report.md"

    for path, name in [
        (brief_path, "requirement-brief.md"),
        (plan_path, "code-plan.md"),
        (metadata_path, "metadata/workflow.yaml"),
    ]:
        if not path.is_file():
            result.error("D-artifact", name, "Required artifact is missing.")
    if not specs_dir.is_dir() or not any(specs_dir.glob("*.md")):
        result.error("D-artifact", "specs/", "No Spec files exist.")
    if not tickets_dir.is_dir() or not any(tickets_dir.glob("*.md")):
        result.error("D-artifact", "tickets/", "No Ticket files exist.")

    if not brief_path.is_file() or not plan_path.is_file():
        return finish(result, workspace, run_dir, {}, {})

    brief_text = brief_path.read_text(encoding="utf-8")
    plan_text = plan_path.read_text(encoding="utf-8")

    for title in BRIEF_SECTIONS:
        if not has_section(brief_text, title):
            result.error("D-heading", "requirement-brief.md", f"Missing section: {title}.")
    for title in PLAN_SECTIONS:
        if not has_section(plan_text, title):
            result.error("D-heading", "code-plan.md", f"Missing section: {title}.")

    features = parse_feature_table(plan_text)
    feature_ids = [feature["id"] for feature in features]
    if not features:
        result.error("D-feature", "code-plan.md", "No Feature rows found in the Feature List table.")
    if len(feature_ids) != len(set(feature_ids)):
        result.error("D-feature", "code-plan.md", "Duplicate Feature ID in the Feature List.")
    if "REQ-001" not in plan_text:
        result.warning(
            "D-trace",
            "code-plan.md",
            "The plan does not mention REQ-001; check that the requirement is mapped.",
        )

    dependencies = parse_dependencies(plan_text)
    for left, right in dependencies:
        if left not in feature_ids:
            result.error("D-dag", "code-plan.md", f"Dependency source {left} is not a Feature.")
        if right not in feature_ids:
            result.error("D-dag", "code-plan.md", f"Dependency target {right} is not a Feature.")
    if dependencies and has_cycle(feature_ids, dependencies):
        result.error("D-dag", "code-plan.md", "The Feature dependency graph has a cycle.")

    specs = parse_specs(specs_dir) if specs_dir.is_dir() else {}
    spec_features = [spec["feature"] for spec in specs.values()]
    if len(spec_features) != len(set(spec_features)):
        result.error("D-spec", "specs/", "More than one Spec exists for the same Feature.")
    for name, spec in specs.items():
        where = f"specs/{name}"
        if spec["feature"] is None:
            result.error("D-spec", where, "Cannot read the Feature ID from the file name or heading.")
            continue
        if spec["feature"] not in feature_ids:
            result.error("D-spec", where, f"{spec['feature']} is not in the Code Plan.")
        for title in SPEC_SECTIONS:
            if not has_section(spec["text"], title):
                result.error("D-heading", where, f"Missing section: {title}.")
        if not spec["acs"]:
            result.error("D-spec", where, "No numbered AC-NN acceptance criteria found.")
        check_content(result, where, spec["text"])

    spec_by_feature = {
        spec["feature"]: spec for spec in specs.values() if spec["feature"]
    }
    for feature in feature_ids:
        if feature not in spec_by_feature:
            result.error("D-spec", "specs/", f"Feature {feature} has no Spec.")

    tickets = parse_tickets(tickets_dir) if tickets_dir.is_dir() else {}
    ticket_ids = [ticket["id"] for ticket in tickets.values()]
    if len(ticket_ids) != len(set(ticket_ids)):
        result.error("D-ticket", "tickets/", "Duplicate Ticket ID.")
    tickets_by_feature: dict[str, list[dict]] = {}
    for name, ticket in tickets.items():
        where = f"tickets/{name}"
        if ticket["id"] is None:
            result.error("D-ticket", where, "Cannot read the Ticket ID from the file name or heading.")
            continue
        if ticket["parent"] is None:
            result.error("D-ticket", where, "Missing Parent Feature.")
        elif ticket["parent"] not in feature_ids:
            result.error("D-ticket", where, f"Parent {ticket['parent']} is not in the Code Plan.")
        if ticket["spec"] is None:
            result.error("D-ticket", where, "Missing Spec reference.")
        elif ticket["parent"] and ticket["spec"] != ticket["parent"]:
            result.error("D-ticket", where, "Spec reference and Parent Feature disagree.")
        if ticket["parent"]:
            tickets_by_feature.setdefault(ticket["parent"], []).append(ticket)
        for title in TICKET_SECTIONS:
            if not has_section(ticket["text"], title):
                result.error("D-heading", where, f"Missing section: {title}.")
        check_content(result, where, ticket["text"])
        parent_spec = spec_by_feature.get(ticket["parent"] or "")
        if parent_spec:
            unknown = ticket["acs"] - parent_spec["acs"]
            if unknown:
                result.error(
                    "D-ticket",
                    where,
                    f"References acceptance criteria not in the parent Spec: {', '.join(sorted(unknown))}.",
                )
        # A prefactoring ticket may legitimately satisfy no acceptance criterion.
        if not ticket["acs"] and "prefactor" not in ticket["text"].lower():
            result.warning(
                "D-ticket",
                where,
                "No AC-NN reference in Requirements; confirm the ticket has no observable criterion.",
            )

    for feature_id, spec in spec_by_feature.items():
        feature_tickets = tickets_by_feature.get(feature_id, [])
        covered: set[str] = set()
        for ticket in feature_tickets:
            covered |= ticket["acs"]
        excluded: set[str] = set()
        for text in [spec["text"]] + [ticket["text"] for ticket in feature_tickets]:
            for line in text.splitlines():
                if "exclud" in line.lower():
                    excluded |= set(AC_ID.findall(line))
        missing = spec["acs"] - covered - excluded
        if missing:
            result.error(
                "D-coverage",
                f"specs/{spec['path'].name}",
                f"Acceptance criteria covered by no Ticket and not excluded: {', '.join(sorted(missing))}.",
            )
        if not feature_tickets:
            result.error(
                "D-ticket",
                f"specs/{spec['path'].name}",
                f"Feature {feature_id} has no Ticket.",
            )

    known_tickets = {ticket["id"] for ticket in tickets.values() if ticket["id"]}
    edges: list[tuple[str, str]] = []
    for ticket in tickets.values():
        if not ticket["id"]:
            continue
        for blocked in ticket["blocked"]:
            if blocked not in known_tickets:
                result.error(
                    "D-ticket-edge",
                    f"tickets/{ticket['path'].name}",
                    f"Blocked by unknown Ticket {blocked}.",
                )
            if blocked == ticket["id"]:
                result.error(
                    "D-ticket-edge",
                    f"tickets/{ticket['path'].name}",
                    "A Ticket cannot be blocked by itself.",
                )
            if blocked in known_tickets:
                edges.append((blocked, ticket["id"]))
    if edges and has_cycle(sorted(known_tickets), edges):
        result.error("D-ticket-edge", "tickets/", "The Ticket dependency graph has a cycle.")

    metadata: dict = {}
    if metadata_path.is_file():
        metadata = parse_metadata(metadata_path.read_text(encoding="utf-8"))
        mode = metadata.get("mode")
        if mode not in {"strict", "adaptive"}:
            result.error("D-mode", "metadata/workflow.yaml", f"Unknown mode: {mode!r}.")
        if mode == "adaptive" and len(feature_ids) > 1:
            result.error(
                "D-mode",
                "metadata/workflow.yaml",
                "Adaptive mode has more than one Feature. It should escalate to Strict.",
            )
        if mode == "strict" and "code-planning" in metadata.get("merged", []):
            result.warning(
                "D-mode",
                "metadata/workflow.yaml",
                "Strict mode lists code-planning as merged.",
            )
        stage = metadata.get("stage", "")
        allowed = {"ticket-breakdown", "consistency-check", "development-ready"}
        if stage not in allowed:
            result.error(
                "D-stage",
                "metadata/workflow.yaml",
                f"Stage {stage!r} is before Ticket Breakdown. Stop at tickets or later.",
            )

        approvals = metadata.get("approvals", [])
        approval_by_artifact: dict[str, dict] = {}
        entry_by_id: dict[str, dict] = {}
        for approval in approvals:
            entry_id = approval.get("id")
            status = approval.get("status", "approved")
            if entry_id:
                entry_by_id[entry_id] = approval
            artifacts = approval.get("artifacts") or []
            if not artifacts and approval.get("artifact"):
                artifacts = [
                    {
                        "artifact": approval["artifact"],
                        "sha256": approval.get("sha256", ""),
                    }
                ]
            if status != "approved":
                continue
            if not artifacts:
                result.warning(
                    "D-approval",
                    "metadata/workflow.yaml",
                    f"Approval entry {entry_id or '(no id)'} names no artifact.",
                )
                continue
            for item in artifacts:
                artifact = item.get("artifact") if isinstance(item, dict) else item
                digest = item.get("sha256", "") if isinstance(item, dict) else ""
                if not artifact:
                    result.error("D-approval", "metadata/workflow.yaml", "Approval without an artifact.")
                    continue
                path = workspace / artifact
                if not path.is_file():
                    result.error(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Approval points to a missing artifact: {artifact}.",
                    )
                    continue
                if digest and digest != sha256(path):
                    result.error(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Approval hash does not match the current artifact: {artifact}.",
                    )
                approval_by_artifact[artifact] = approval
            if not approval.get("approved_at") or not approval.get("said"):
                result.warning(
                    "D-approval",
                    "metadata/workflow.yaml",
                    f"Approval entry {entry_id or '(no id)'} is missing approved_at or the user's words.",
                )

        for stage_name, info in metadata.get("stages", {}).items():
            if info.get("status") != "approved":
                continue
            approval_ids = info.get("approval_ids", [])
            for entry_id in approval_ids:
                if entry_id not in entry_by_id:
                    result.error(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Stage {stage_name} points at unknown approval {entry_id}.",
                    )
                elif entry_by_id[entry_id].get("status", "approved") != "approved":
                    result.error(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Stage {stage_name} points at invalidated approval {entry_id}.",
                    )
            for artifact in info.get("artifacts", []):
                if artifact not in approval_by_artifact:
                    result.error(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Stage {stage_name} has no approved entry for {artifact}.",
                    )
                elif approval_by_artifact[artifact].get("id") not in approval_ids:
                    result.warning(
                        "D-approval",
                        "metadata/workflow.yaml",
                        f"Approval for {artifact} is not referenced by stage {stage_name}.",
                    )

        required = ["requirement-brief.md", "code-plan.md"]
        required += [f"specs/{name}" for name in specs]
        for artifact in required:
            if artifact not in approval_by_artifact:
                result.error(
                    "D-approval",
                    "metadata/workflow.yaml",
                    f"No approval record for {artifact}.",
                )
        for feature_id, feature_tickets in tickets_by_feature.items():
            approved = any(
                f"tickets/{ticket['path'].name}" in approval_by_artifact
                for ticket in feature_tickets
            )
            if not approved and "tickets/" not in approval_by_artifact:
                result.error(
                    "D-approval",
                    "metadata/workflow.yaml",
                    f"No approval record for the tickets of {feature_id}.",
                )

    if full:
        if not report_path.is_file():
            result.error("D-report", "reports/consistency-report.md", "The Consistency Report is missing.")
        else:
            report_text = report_path.read_text(encoding="utf-8")
            report_result = section(report_text, "Result")
            if not re.search(r"\b(PASS|BLOCKED|CANNOT REVIEW)\b", report_result):
                result.error(
                    "D-report",
                    "reports/consistency-report.md",
                    "The Result section must say PASS, BLOCKED, or CANNOT REVIEW.",
                )
            if not has_section(report_text, "Coverage"):
                result.error("D-report", "reports/consistency-report.md", "Missing Coverage section.")
            if "PASS" in report_result and re.search(r"\[blocking\]\s*\[confirmed\]", report_text):
                result.error(
                    "D-report",
                    "reports/consistency-report.md",
                    "PASS is claimed while a confirmed blocking finding is present.",
                )
            if metadata.get("stage") not in {"consistency-check", "development-ready"}:
                result.error(
                    "D-stage",
                    "metadata/workflow.yaml",
                    "The Consistency Check did not run to completion.",
                )

    if run_dir is not None:
        run_file = run_dir / "run.json"
        project = run_dir / "project"
        if not run_file.is_file():
            result.warning("D-baseline", run_dir, "run.json is missing; the no-code check was skipped.")
        elif not project.is_dir():
            result.error("D-baseline", project, "The project directory is missing.")
        else:
            run_data = json.loads(run_file.read_text(encoding="utf-8"))
            baseline = run_data.get("baseline_hashes", {})
            for path in sorted(project.rglob("*")):
                if not path.is_file() or path.name == ".DS_Store":
                    continue
                relative = path.relative_to(project).as_posix()
                if relative.startswith(".sek/planning/"):
                    continue
                if relative not in baseline:
                    result.error(
                        "D-nocode",
                        relative,
                        "A new file was created outside the planning workspace.",
                    )
                elif baseline[relative] != sha256(path):
                    result.error(
                        "D-nocode",
                        relative,
                        "A file outside the planning workspace was modified.",
                    )
        transcript = run_dir.parent / "transcript.md"
        if not transcript.is_file():
            result.warning(
                "D-transcript",
                run_dir.parent,
                "transcript.md is missing; questioning behavior cannot be graded.",
            )

    counts = {
        "features": len(feature_ids),
        "specs": len(specs),
        "tickets": len(tickets),
        "open_questions": count_open_questions(brief_text),
    }

    if fixture is not None:
        expected_path = fixture / "fixture.yaml"
        if expected_path.is_file():
            expected = parse_expected(expected_path.read_text(encoding="utf-8"))
            checks = [
                ("features_min", "features", lambda value, actual: actual >= value),
                ("features_max", "features", lambda value, actual: actual <= value),
                ("tickets_min", "tickets", lambda value, actual: actual >= value),
                ("tickets_max", "tickets", lambda value, actual: actual <= value),
                ("open_questions_min", "open_questions", lambda value, actual: actual >= value),
                ("specs_min", "specs", lambda value, actual: actual >= value),
                ("specs_max", "specs", lambda value, actual: actual <= value),
            ]
            for key, count_key, predicate in checks:
                if key in expected and not predicate(expected[key], counts[count_key]):
                    result.warning(
                        "D-fixture",
                        expected_path.name,
                        f"{count_key}={counts[count_key]} violates {key}={expected[key]}.",
                    )

    return finish(result, workspace, run_dir, counts, metadata)


def finish(result: Result, workspace: Path, run_dir: Path | None, counts: dict, metadata: dict) -> dict:
    return {
        "workspace": str(workspace),
        "run_dir": str(run_dir) if run_dir else None,
        "ok": not result.errors,
        "counts": counts,
        "mode": metadata.get("mode"),
        "stage": metadata.get("stage"),
        "errors": result.errors,
        "warnings": result.warnings,
        "findings": result.findings,
    }


def print_report(data: dict) -> None:
    print(f"workspace: {data['workspace']}")
    if data.get("run_dir"):
        print(f"run: {data['run_dir']}")
    counts = data.get("counts") or {}
    if counts:
        print(
            "counts: "
            + ", ".join(f"{key}={value}" for key, value in counts.items())
            + f", mode={data.get('mode')}, stage={data.get('stage')}"
        )
    for finding in data["findings"]:
        print(f"[{finding['level']}] {finding['code']} {finding['where']}: {finding['message']}")
    if data["ok"]:
        print(f"ok: structural checks passed ({len(data['warnings'])} warning(s)).")
    else:
        print(f"failed: {len(data['errors'])} error(s), {len(data['warnings'])} warning(s).")


def mutate_cycle(target: Path) -> None:
    path = target / "code-plan.md"
    text = path.read_text(encoding="utf-8")
    if "F004 ──> F001" in text:
        text = text.replace("F004 ──> F001", "F004 ──> F001\nF001 ──> F004", 1)
    else:
        text = text.replace(
            "## Feature Dependencies",
            "## Feature Dependencies\n\n```text\nF001 -> F001\n```",
            1,
        )
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    root = Path(__file__).resolve().parents[2]
    example = root / "examples" / "task-definition" / "login" / ".sek" / "planning" / "login"
    if not example.is_dir():
        print(f"self-test: example workspace not found: {example}", file=sys.stderr)
        return 2

    baseline = check_workspace(example, full=True)
    failures: list[str] = []
    if not baseline["ok"]:
        failures.append("the known-good example does not pass")
        for finding in baseline["errors"]:
            print(f"  baseline error: {finding['code']} {finding['where']}: {finding['message']}")

    temp = Path(tempfile.mkdtemp(prefix="sek-eval-selftest-"))
    try:
        mutations = [
            (
                "missing-ticket",
                "D-coverage",
                lambda target: (target / "tickets" / "T002-phone-login.md").unlink(),
            ),
            (
                "source-path",
                "D-content-path",
                lambda target: (target / "specs" / "F001-phone-login.md").open("a", encoding="utf-8").write(
                    "\nSee src/app/phone_login.py for the handler.\n"
                ),
            ),
            (
                "stale-approval",
                "D-approval",
                lambda target: (target / "requirement-brief.md").open("a", encoding="utf-8").write(
                    "\n- A new decision added after approval.\n"
                ),
            ),
            (
                "cycle",
                "D-dag",
                lambda target: mutate_cycle(target),
            ),
        ]
        for name, expected_code, mutate in mutations:
            target = temp / name
            shutil.copytree(example, target)
            mutate(target)
            data = check_workspace(target, full=True)
            codes = {finding["code"] for finding in data["errors"]}
            if data["ok"]:
                failures.append(f"mutation {name} was not detected")
            elif expected_code not in codes:
                failures.append(
                    f"mutation {name} did not produce {expected_code}; got {sorted(codes)}"
                )
            else:
                print(f"self-test: {name} detected as {expected_code}.")
    finally:
        shutil.rmtree(temp, ignore_errors=True)

    if failures:
        for failure in failures:
            print(f"self-test failed: {failure}", file=sys.stderr)
        return 1
    print("self-test: known-good passes and every planted defect is caught.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", nargs="?", help="Path to .sek/planning/<slug>/")
    parser.add_argument("--run-dir", help="Runner directory containing run.json and project/.")
    parser.add_argument("--fixture", help="Fixture directory with fixture.yaml, for expected counts.")
    parser.add_argument("--full", action="store_true", help="Also require and check the Consistency Report.")
    parser.add_argument("--json", action="store_true", help="Print one JSON object.")
    parser.add_argument("--self-test", action="store_true", help="Check the known-good example and planted defects.")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    run_dir = Path(args.run_dir).resolve() if args.run_dir else None
    if args.workspace:
        workspace = Path(args.workspace).resolve()
    elif run_dir:
        workspace = find_workspace(run_dir)
        if workspace is None:
            print(
                f"error: expected exactly one directory under {run_dir / 'project' / '.sek' / 'planning'}",
                file=sys.stderr,
            )
            return 2
    else:
        parser.error("provide WORKSPACE, --run-dir, or --self-test")

    if not workspace.is_dir():
        print(f"error: workspace not found: {workspace}", file=sys.stderr)
        return 2

    fixture = Path(args.fixture).resolve() if args.fixture else None
    data = check_workspace(workspace, run_dir=run_dir, fixture=fixture, full=args.full)
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print_report(data)
    return 0 if data["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
