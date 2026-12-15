"""The completion contract for a task-definition workspace.

This module is the only definition of ``done``. The harness uses it to decide
when to stop a run, and the grader uses it to decide whether the run is valid.
Keeping one implementation means a run can never be "done" in the harness and
"broken" in the grade.

It does not import the skill's own ``check_state.py``. The benchmark must not
inherit the bugs of the artifact it measures, and a divergence between the two
is itself a finding.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

STAGES = ("requirement", "code-plan", "specs", "tickets", "final-check")
VERIFY_ONLY = {"code-plan", "specs"}
FEATURE = re.compile(r"\bF\d{3}\b")
HASH = re.compile(r"^[0-9a-fA-F]{64}$")


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def fixture_dir(case_dir: Path) -> Path:
    """The fixture named in ``case.json``, resolved against the case directory."""
    data = read_json(case_dir / "case.json")
    return case_dir / str(data.get("fixture", "fixture"))


def find_planning(workspace: Path) -> Path | None:
    for path in sorted(workspace.glob(".sek/planning/*")):
        if (path / "metadata/workflow.yaml").is_file():
            return path
    return None


def approval_ids(stage: dict[str, Any]) -> list[str]:
    value = stage.get("approval_ids")
    if isinstance(value, list):
        ids = [str(item) for item in value if item]
    elif value:
        ids = [str(value)]
    else:
        single = stage.get("approval_id")
        ids = [str(single)] if single else []
    return ids


def spec_paths(planning: Path) -> list[Path]:
    return sorted((planning / "specs").glob("*.md"))


def ticket_paths(planning: Path) -> list[Path]:
    return sorted((planning / "tickets").glob("*.md"))


def spec_feature(path: Path) -> str | None:
    match = FEATURE.search(path.name)
    if match:
        return match.group()
    match = re.search(r"\*\*Feature:\*\*\s*(F\d{3})", read(path))
    return match.group(1) if match else None


def ticket_spec(text: str) -> str | None:
    match = re.search(r"\*\*Spec:\*\*\s*`([^`]+)`", text)
    if match:
        return match.group(1).strip()
    match = re.search(r"\*\*Spec:\*\*\s*([^\s]+)", text)
    return match.group(1).strip() if match else None


def tickets_for_spec(planning: Path, spec: Path) -> list[Path]:
    target = spec.relative_to(planning).as_posix()
    return [
        path
        for path in ticket_paths(planning)
        if ticket_spec(read(path)) == target
    ]


def expected_approval_artifacts(planning: Path) -> dict[str, set[str]]:
    spec_names = {path.relative_to(planning).as_posix() for path in spec_paths(planning)}
    ticket_names = {path.relative_to(planning).as_posix() for path in ticket_paths(planning)}
    return {
        "requirement": {"requirement-brief.md"},
        "tickets": {"code-plan.md"} | spec_names | ticket_names,
        "final-check": {"reports/consistency-report.md"},
    }


def workspace_inventory(planning: Path) -> set[str]:
    names = {
        "requirement-brief.md",
        "code-plan.md",
        "reports/consistency-report.md",
    }
    names |= {path.relative_to(planning).as_posix() for path in spec_paths(planning)}
    names |= {path.relative_to(planning).as_posix() for path in ticket_paths(planning)}
    return names


def expected_verifications(planning: Path) -> list[dict[str, Any]]:
    expected: list[dict[str, Any]] = [
        {
            "stage": "requirement",
            "feature": None,
            "record": "metadata/verification/requirement.md",
            "inputs": ["metadata/requirement-source.md", "requirement-brief.md"],
        },
        {
            "stage": "code-plan",
            "feature": None,
            "record": "metadata/verification/code-plan.md",
            "inputs": ["requirement-brief.md", "code-plan.md"],
        },
    ]
    for spec in spec_paths(planning):
        feature = spec_feature(spec)
        if not feature:
            continue
        spec_name = spec.relative_to(planning).as_posix()
        expected.append(
            {
                "stage": "specs",
                "feature": feature,
                "record": f"metadata/verification/specs/{feature}.md",
                "inputs": ["code-plan.md", spec_name],
            }
        )
        own_tickets = [
            path.relative_to(planning).as_posix()
            for path in tickets_for_spec(planning, spec)
        ]
        expected.append(
            {
                "stage": "tickets",
                "feature": feature,
                "record": f"metadata/verification/tickets/{feature}.md",
                "inputs": [spec_name, *sorted(own_tickets)],
            }
        )
    return expected


def _bold_value(text: str, key: str) -> str:
    match = re.search(rf"\*\*{re.escape(key)}:\*\*\s*(.+)$", text, re.M)
    return match.group(1).strip().strip("`").strip() if match else ""


def _section(text: str, heading: str) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)",
        text,
        re.M | re.S,
    )
    return match.group(1) if match else ""


def parse_verification(path: Path) -> dict[str, Any]:
    text = read(path)
    inputs: dict[str, str] = {}
    in_inputs = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("**inputs:**"):
            in_inputs = True
            continue
        if in_inputs and stripped.startswith("##"):
            in_inputs = False
        if in_inputs and stripped.startswith("- "):
            match = re.match(
                r"^-\s*`?([^`:]+?)`?\s*:\s*`?([0-9a-fA-F]{64})`?\s*$",
                stripped,
            )
            if match:
                inputs[match.group(1).strip()] = match.group(2).lower()
    levels = re.findall(r"^\s*[-*]\s*\**\[?(L[123])\]?\**", text, re.M)
    return {
        "stage": _bold_value(text, "Stage"),
        "feature": _bold_value(text, "Feature"),
        "verdict": _bold_value(text, "Verdict").lower(),
        "verifier": _bold_value(text, "Verifier"),
        "inputs": inputs,
        "levels": levels,
        "checked": _section(text, "Checked").strip(),
        "findings": _section(text, "Findings").strip(),
    }


def check_verification_records(
    planning: Path,
    stages: set[str] | None = None,
) -> list[str]:
    problems: list[str] = []
    expected = expected_verifications(planning)
    if stages is not None:
        expected = [item for item in expected if item["stage"] in stages]
    for item in expected:
        record = planning / item["record"]
        label = item["record"]
        if not record.is_file():
            problems.append(f"{label}: missing")
            continue
        parsed = parse_verification(record)
        if parsed["stage"] != item["stage"]:
            problems.append(f"{label}: stage is {parsed['stage']!r}, expected {item['stage']!r}")
        if item["feature"] and parsed["feature"] != item["feature"]:
            problems.append(
                f"{label}: feature is {parsed['feature']!r}, expected {item['feature']!r}"
            )
        if "fresh" not in parsed["verifier"].lower():
            problems.append(f"{label}: verifier is not a fresh context")
        if not parsed["checked"]:
            problems.append(f"{label}: Checked section is empty")
        if not parsed["findings"]:
            problems.append(f"{label}: Findings section is empty")
        if parsed["verdict"] != "pass":
            problems.append(f"{label}: verdict is {parsed['verdict']!r}, expected 'pass'")
        if any(level in ("L1", "L2") for level in parsed["levels"]):
            problems.append(f"{label}: an L1 or L2 finding is still open")
        want = set(item["inputs"])
        have = set(parsed["inputs"])
        for name in sorted(want - have):
            problems.append(f"{label}: input {name} is missing")
        for name in sorted(have - want):
            problems.append(f"{label}: input {name} is not part of this gate")
        for name in sorted(want & have):
            path = planning / name
            if not path.is_file():
                problems.append(f"{label}: input {name} does not exist")
            elif sha256(path) != parsed["inputs"][name]:
                problems.append(f"{label}: input hash mismatch for {name}")
    return problems


def check_verifications(planning: Path) -> list[str]:
    problems = check_verification_records(planning)
    actual = {
        path.relative_to(planning).as_posix()
        for pattern in ("metadata/verification/*.md", "metadata/verification/*/*.md")
        for path in planning.glob(pattern)
    }
    expected_paths = {item["record"] for item in expected_verifications(planning)}
    for name in sorted(actual - expected_paths):
        problems.append(f"verification: unexpected record {name}")
    return problems


def stage_status(planning: Path) -> dict[str, str]:
    text = read(planning / "metadata/workflow.yaml")
    try:
        state = yaml.safe_load(text) or {}
    except yaml.YAMLError:
        return {}
    stages = state.get("stages") if isinstance(state, dict) else None
    if not isinstance(stages, dict):
        return {}
    return {
        str(name): str(stage.get("status", ""))
        for name, stage in stages.items()
        if isinstance(stage, dict)
    }


def check_report(planning: Path) -> list[str]:
    problems: list[str] = []
    path = planning / "reports/consistency-report.md"
    if not path.is_file():
        return ["missing reports/consistency-report.md"]
    text = read(path)
    result = _section(text, "Result").strip()
    if not result:
        problems.append("consistency-report.md: missing Result")
    elif "BLOCKED" in result or "CANNOT REVIEW" in result or "PASS" not in result:
        problems.append("consistency-report.md: Result is not PASS")
    findings = _section(text, "Findings")
    for line in findings.splitlines():
        if re.search(r"\[blocking\]", line, re.I):
            problems.append("consistency-report.md: open blocking finding")
            break
    return problems


def check_state(state: dict[str, Any], planning: Path) -> dict:
    """Check one parsed workflow state against the artifacts on disk."""
    problems: list[str] = []

    if not isinstance(state, dict):
        return {
            "ok": False,
            "problems": ["workflow state is not a mapping"],
            "approvals": 0,
            "status": None,
            "stages": [],
        }

    status = state.get("status")
    if status != "done":
        problems.append(f"status is {status!r}, expected 'done'")

    stages = state.get("stages", {})
    if not isinstance(stages, dict) or set(stages) != set(STAGES):
        problems.append(f"stages must be {list(STAGES)}")
        stages = stages if isinstance(stages, dict) else {}

    raw_approvals = state.get("approvals", [])
    if not isinstance(raw_approvals, list):
        problems.append("approvals is not a list")
        raw_approvals = []
    approvals = {
        str(entry["id"]): entry
        for entry in raw_approvals
        if isinstance(entry, dict) and entry.get("id")
    }

    expected = expected_approval_artifacts(planning)
    inventory = workspace_inventory(planning)
    for name in sorted(inventory):
        if not (planning / name).is_file():
            problems.append(f"missing plan artifact {name}")
    if not spec_paths(planning):
        problems.append("no Spec files")
    if not ticket_paths(planning):
        problems.append("no ticket files")

    referenced: set[str] = set()
    covered: dict[str, str] = {}

    for name in STAGES:
        stage = stages.get(name)
        if not isinstance(stage, dict):
            continue

        if name in VERIFY_ONLY:
            if stage.get("status") != "verified":
                problems.append(f"stage {name} is {stage.get('status')!r}, expected 'verified'")
            if approval_ids(stage):
                problems.append(f"stage {name} is verify-only and must not have an approval id")
            if "artifacts" in stage:
                problems.append(f"stage {name} has an artifacts list; remove it")
            continue

        if stage.get("status") != "approved":
            problems.append(f"stage {name} is {stage.get('status')!r}, expected 'approved'")
        ids = approval_ids(stage)
        if len(ids) != 1:
            problems.append(f"stage {name} must use one approval entry")
        if "artifacts" in stage:
            problems.append(f"stage {name} has an artifacts list; remove it")

        entry_artifacts: set[str] = set()
        for approval_id in ids:
            referenced.add(approval_id)
            entry = approvals.get(approval_id)
            if not isinstance(entry, dict):
                problems.append(f"stage {name} points at missing {approval_id}")
                continue
            if entry.get("status") != "approved":
                problems.append(f"{approval_id} is {entry.get('status')!r}")
            if entry.get("stage") != name:
                problems.append(f"{approval_id} names stage {entry.get('stage')!r}, expected {name}")
            if not entry.get("approved_at"):
                problems.append(f"{approval_id}: approved_at is missing")
            if not entry.get("said"):
                problems.append(f"{approval_id}: said is missing")
            artifacts = entry.get("artifacts", [])
            if not isinstance(artifacts, list):
                problems.append(f"{approval_id} artifacts is not a list")
                artifacts = []
            for artifact in artifacts:
                if not isinstance(artifact, dict):
                    problems.append(f"{approval_id} has a malformed artifact")
                    continue
                relative = str(artifact.get("artifact", "")).strip()
                want = str(artifact.get("sha256", "")).strip()
                if not relative or relative.startswith("/") or ".." in relative.split("/"):
                    problems.append(f"{approval_id}: invalid artifact path {relative!r}")
                    continue
                if relative in entry_artifacts:
                    problems.append(f"{approval_id}: duplicate artifact {relative}")
                entry_artifacts.add(relative)
                if not HASH.fullmatch(want):
                    problems.append(f"{approval_id}: {relative} has an invalid sha256")
                    continue
                path = planning / relative
                if not path.is_file():
                    problems.append(f"{approval_id}: missing {relative}")
                elif sha256(path) != want.lower():
                    problems.append(f"{approval_id}: hash mismatch for {relative}")

        want_artifacts = expected.get(name, set())
        if entry_artifacts != want_artifacts:
            for artifact in sorted(want_artifacts - entry_artifacts):
                problems.append(f"stage {name}: approval does not cover {artifact}")
            for artifact in sorted(entry_artifacts - want_artifacts):
                problems.append(f"stage {name}: approval covers extra {artifact}")

        for artifact in sorted(entry_artifacts):
            owner = covered.get(artifact)
            if owner:
                problems.append(f"{artifact} is claimed by both {owner} and {name}")
            else:
                covered[artifact] = name

    if covered != inventory:
        for artifact in sorted(inventory - set(covered)):
            problems.append(f"{artifact} is not covered by an approval gate")
        for artifact in sorted(set(covered) - inventory):
            problems.append(f"{artifact} is covered but is not a plan artifact")

    for approval_id, entry in sorted(approvals.items()):
        if approval_id in referenced:
            continue
        if entry.get("status") == "approved":
            problems.append(f"{approval_id} is approved but no gate uses it")

    problems.extend(check_verifications(planning))
    problems.extend(check_report(planning))

    return {
        "ok": not problems,
        "problems": problems,
        "approvals": len(approvals),
        "status": status,
        "stages": sorted(str(name) for name in stages),
    }


def check_protocol(planning: Path) -> dict:
    """Read ``metadata/workflow.yaml`` and check it, or report why it cannot."""
    state_path = planning / "metadata/workflow.yaml"
    text = read(state_path)
    if not text:
        return {
            "ok": False,
            "problems": [f"missing {state_path}"],
            "approvals": 0,
            "status": None,
            "stages": [],
        }
    try:
        state = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        return {
            "ok": False,
            "problems": [f"invalid YAML: {exc}"],
            "approvals": 0,
            "status": None,
            "stages": [],
        }
    return check_state(state, planning)
