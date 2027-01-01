"""Shared parsing and integrity checks for a plan-it workspace.

The skill ships only the Python standard library. This module is imported by
``check_plan.py``, ``check_verify.py``, and ``check_state.py`` when those
scripts run from the skill's ``scripts`` directory.

The functions return lists of human-readable problems. An empty list means the
check passed. They do not raise on missing files; a missing input is a problem
the caller prints and the agent fixes.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

AC = re.compile(r"\bAC-\d+\b")
AC_DEFINITION = re.compile(r"[-*]\s+(\*\*|`|)(AC-\d+)\1\s*[:：]\s*\S")
FEATURE = re.compile(r"\bF\d{3}\b")
TICKET = re.compile(r"\bT\d{3}\b")
REQ = re.compile(r"\bREQ-\d+\b")
EDGE = re.compile(r"\b(F\d{3})\b\s*(?:──>|-->|->|→|=>)\s*\b(F\d{3})\b")
STORY_REFERENCE = re.compile(
    r"^\s*(?:[-*]\s+)?(?:S\d+[,，]\s*)?(?:(?:User )?Stor(?:y|ies)\s+|(?:用户)?故事\s*)"
    r"(\d+(?:\s*[,、，]\s*\d+)*)(?![0-9a-z])", re.I | re.M
)
EXCLUDED = re.compile(
    r"(?:[-*]\s+)?(?:excluded?|not covered)[:：\s]+"
    r"(?:(AC-\d+)|(?:Story\s+|(?:用户)?故事\s*)(\d+))(?=$|[\s—–:：-])(.*)", re.I
)
FILE_LINE = re.compile(r"\b[\w.-]+/[\w./-]+:\d+\b")

TICKET_TYPES = {
    "feature",
    "foundation",
    "integration",
    "refactor",
    "migration",
    "testing",
}

BRIEF_SECTIONS = (
    "Problem",
    "Business Goal",
    "Actors",
    "Known Requirements",
    "Business Constraints",
    "Confirmed Decisions",
    "Assumptions",
    "Open Questions",
    "Acceptance Expectations",
)

SPEC_SECTIONS = (
    "Problem",
    "Goal",
    "Scope",
    "Out of Scope",
    "User Stories",
    "Functional Requirements",
    "Business Rules",
    "Acceptance Criteria",
    "Testing Decisions",
    "Dependencies",
    "Open Questions",
)

TICKET_SECTIONS = (
    "Scope",
    "Out of Scope",
    "Blocked by",
    "Testing Strategy",
    "Acceptance Criteria",
)
LEGACY_TICKET_SECTIONS = (
    "What to Build",
    "Why This Is a Separate Ticket",
    "Requirements",
    "Implementation Guidance",
    "Completion Criteria",
)
AC_CHECKBOX = re.compile(r"[-*]\s+\[[ xX]\]\s+(AC-\d+)")

STAGES = ("requirement", "code-plan", "specs", "tickets", "final-check")

_SENSITIVE_KEY = (
    r"(?:token|password|passwd|secret|api[_-]?key|authorization|密码|cookie"
    r"|session(?:[_-]?id)?|\bsid)"
)
SENSITIVE_EVIDENCE = re.compile(
    rf"""{_SENSITIVE_KEY}(?:\s*['"])?\s*[:=]"""
    # Whitespace separates values only for flags, not prose such as "Token rotation".
    rf"""|(?<![\w-])-{{1,2}}(?:[a-z0-9]+[-_])*{_SENSITIVE_KEY}['"]?\s+\S"""
    r"|bearer\s+|://[^/\s]+@|gh[pousr]_|github_pat_|-----BEGIN .*PRIVATE KEY",
    re.IGNORECASE,
)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def section(text: str, heading: str) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)",
        text,
        re.M | re.S,
    )
    return match.group(1) if match else ""


def has_heading(text: str, heading: str) -> bool:
    return bool(re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.M))


def duplicate_acceptance_sections(text: str) -> bool:
    return len(re.findall(r"^##[ \t]+Acceptance Criteria[ \t]*$", text, re.M)) > 1


def bullets(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if re.match(r"^\s*[-*]\s+\S", line)
    ]


def is_placeholder(line: str) -> bool:
    stripped = line.strip()
    if re.match(r"^[-*]\s*<[^>]+>", stripped):
        return True
    if re.match(r"^\|\s*<[^>]+>", stripped):
        return True
    if re.fullmatch(r"<[^>]+>", stripped):
        return True
    return "<title>" in stripped or "<slug>" in stripped


def placeholder_lines(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if is_placeholder(line)
    ]


def artifact_rel(value: str) -> str | None:
    """Normalize a workspace-relative artifact path, or return None."""
    value = value.strip().strip("`").strip()
    value = value.replace("\\", "/")
    if not value or value.startswith("/"):
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return value


def feature_table(plan: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in section(plan, "Feature List").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and FEATURE.fullmatch(cells[0]):
            rows.append(cells)
    return rows


def feature_rows(plan: str) -> dict[str, list[str]]:
    return {
        cells[0]: cells[1:]
        for cells in feature_table(plan)
        if len(cells) >= 4
    }


def feature_rationale(plan: str) -> set[str]:
    found = set()
    for line in section(plan, "Split Rationale").splitlines():
        match = re.match(r"^\s*[-*]\s*\**\s*(F\d{3})", line)
        if match:
            found.add(match.group(1))
    return found


def feature_edges(plan: str) -> set[tuple[str, str]]:
    body = section(plan, "Feature Dependencies")
    return {(match.group(1), match.group(2)) for match in EDGE.finditer(body)}


def feature_order(plan: str) -> list[str]:
    order: list[str] = []
    for line in section(plan, "Suggested Order").splitlines():
        match = re.match(r"^\s*(?:\d+\.|[-*])\s*(F\d{3})\b", line)
        if match:
            order.append(match.group(1))
    return order


def cycle(edges: dict[str, set[str]]) -> str | None:
    visiting: dict[str, int] = {}
    done: set[str] = set()

    def visit(node: str) -> str | None:
        if node in visiting:
            return " -> ".join(list(visiting)[visiting[node]:] + [node])
        if node in done:
            return None
        visiting[node] = len(visiting)
        for child in sorted(edges.get(node, set())):
            found = visit(child)
            if found:
                return found
        del visiting[node]
        done.add(node)
        return None

    for node in sorted(edges):
        found = visit(node)
        if found:
            return found
    return None


def plan_sections(workspace: Path) -> tuple[str, str]:
    return read(workspace / "requirement-brief.md"), read(workspace / "code-plan.md")


def specs(workspace: Path) -> list[Path]:
    return sorted((workspace / "specs").glob("*.md"))


def spec_feature(text: str) -> str | None:
    match = re.search(r"\*\*Feature:\*\*\s*(F\d{3})", text)
    return match.group(1) if match else None


def spec_requirement(text: str) -> str | None:
    match = re.search(r"\*\*Requirement:\*\*\s*(REQ-\d+)", text)
    return match.group(1) if match else None


def _criterion_lines(text: str) -> list[tuple[str, str]]:
    return [
        (match.group(2), line)
        for line in section(text, "Acceptance Criteria").splitlines()
        if (match := AC_DEFINITION.match(line.strip()))
    ]


def spec_criteria(text: str) -> set[str]:
    return {ac for ac, _ in _criterion_lines(text)}


def specs_by_feature(workspace: Path) -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    for path in specs(workspace):
        feature = spec_feature(read(path))
        if feature is None:
            match = FEATURE.search(path.name)
            feature = match.group() if match else ""
        if feature:
            found.setdefault(feature, []).append(path)
    return found


def tickets(workspace: Path) -> list[Path]:
    return sorted((workspace / "tickets").glob("*.md"))


def ticket_id(path: Path) -> str | None:
    match = TICKET.search(path.name)
    return match.group() if match else None


def ticket_parent(text: str) -> str | None:
    match = re.search(r"\*\*Parent Feature:\*\*\s*(F\d{3})", text)
    return match.group(1) if match else None


def ticket_spec(text: str) -> str | None:
    match = re.search(r"\*\*Spec:\*\*\s*`([^`]+)`", text)
    if match:
        return artifact_rel(match.group(1))
    match = re.search(r"\*\*Spec:\*\*\s*([^\s]+)", text)
    return artifact_rel(match.group(1)) if match else None


def ticket_type(text: str) -> str | None:
    match = re.search(r"\*\*Type:\*\*\s*(.+)$", text, re.M)
    if not match:
        return None
    value = match.group(1).strip().strip("`").strip()
    if "|" in value:
        return None
    return value.lower()


def ticket_references(text: str) -> tuple[set[str], list[str]]:
    if has_heading(text, "Requirements"):
        return set(AC.findall(section(text, "Requirements"))), []

    references: set[str] = set()
    problems: list[str] = []
    for line in section(text, "Acceptance Criteria").splitlines():
        if not line.strip():
            continue
        match = AC_CHECKBOX.fullmatch(line.strip())
        if not match:
            ids = ", ".join(AC.findall(line)) or "missing ID"
            problems.append(f"expected a single AC checkbox ({ids})")
            continue
        ac = match.group(1)
        if ac in references:
            problems.append(f"duplicate {ac}")
        references.add(ac)
    return references, problems


def ticket_covers(text: str) -> set[str]:
    return ticket_references(text)[0]


def ticket_blocked_by(text: str) -> set[str]:
    body = section(text, "Blocked by")
    return set(TICKET.findall(body))


def tickets_for_spec(workspace: Path, spec_path: Path) -> list[Path]:
    target = spec_path.relative_to(workspace).as_posix()
    found = []
    for path in tickets(workspace):
        declared = ticket_spec(read(path))
        if declared == target:
            found.append(path)
    return found


def requirements(text: str) -> set[str]:
    return set(REQ.findall(text))


def check_brief(workspace: Path) -> list[str]:
    problems: list[str] = []
    source = workspace / "metadata" / "requirement-source.md"
    brief_path = workspace / "requirement-brief.md"

    if not source.is_file():
        problems.append("missing metadata/requirement-source.md")
    elif not read(source).strip():
        problems.append("metadata/requirement-source.md is empty")

    if not brief_path.is_file():
        problems.append("missing requirement-brief.md")
        return problems

    brief = read(brief_path)
    first = brief.splitlines()[0] if brief.splitlines() else ""
    if not REQ.search(first):
        problems.append("requirement-brief.md: title has no REQ id")

    for heading in BRIEF_SECTIONS:
        if not has_heading(brief, heading):
            problems.append(f"requirement-brief.md: missing section {heading}")

    if not bullets(section(brief, "Known Requirements")):
        problems.append("requirement-brief.md: Known Requirements has no entry")
    if not bullets(section(brief, "Acceptance Expectations")):
        problems.append("requirement-brief.md: Acceptance Expectations has no entry")

    for line in placeholder_lines(brief):
        problems.append(f"requirement-brief.md: unfilled placeholder {line}")

    return problems


def check_plan(workspace: Path) -> list[str]:
    problems: list[str] = []
    brief, plan = plan_sections(workspace)
    if not (workspace / "requirement-brief.md").is_file():
        problems.append("missing requirement-brief.md")
    if not (workspace / "code-plan.md").is_file():
        problems.append("missing code-plan.md")
        return problems

    rows = feature_rows(plan)
    if not rows:
        problems.append("code-plan.md: Feature List has no Feature row")

    seen_rows: set[str] = set()
    for cells in feature_table(plan):
        if len(cells) < 4:
            problems.append(f"code-plan.md: {cells[0]} row has fewer than four cells")
            continue
        if cells[0] in seen_rows:
            problems.append(f"code-plan.md: duplicate Feature row {cells[0]}")
        seen_rows.add(cells[0])

    for feature, cells in rows.items():
        if len(cells) < 3 or any(not cell for cell in cells[:3]):
            problems.append(f"code-plan.md: {feature} has an empty Feature, Boundary, or Independent Value cell")
        if any("<" in cell and ">" in cell for cell in cells):
            problems.append(f"code-plan.md: {feature} has an unfilled table cell")

    rationale = feature_rationale(plan)
    for feature in sorted(set(rows) - rationale):
        problems.append(f"code-plan.md: {feature} has no Split Rationale line")
    for feature in sorted(rationale - set(rows)):
        problems.append(f"code-plan.md: rationale names {feature}, which is not in the Feature List")

    edges: dict[str, set[str]] = {feature: set() for feature in rows}
    for parent, child in feature_edges(plan):
        if parent not in rows:
            problems.append(f"code-plan.md: edge starts at unknown {parent}")
        if child not in rows:
            problems.append(f"code-plan.md: edge ends at unknown {child}")
        if parent in rows and child in rows:
            edges[parent].add(child)

    found_cycle = cycle(edges)
    if found_cycle:
        problems.append(f"code-plan.md: Feature graph has a cycle at {found_cycle}")

    order = feature_order(plan)
    if len(order) != len(set(order)):
        problems.append("code-plan.md: Suggested Order repeats a Feature")
    missing = set(rows) - set(order)
    extra = set(order) - set(rows)
    for feature in sorted(missing):
        problems.append(f"code-plan.md: Suggested Order omits {feature}")
    for feature in sorted(extra):
        problems.append(f"code-plan.md: Suggested Order names unknown {feature}")
    if set(rows) == set(order) and len(order) == len(set(order)):
        position = {feature: index for index, feature in enumerate(order)}
        for parent, children in edges.items():
            for child in children:
                if position[parent] >= position[child]:
                    problems.append(
                        f"code-plan.md: Suggested Order puts {parent} after its dependency {child}"
                    )

    constraints = bullets(section(plan, "Global Constraints"))
    for line in constraints:
        if "source" not in line.lower():
            problems.append(f"code-plan.md: global constraint has no source: {line}")

    for line in placeholder_lines(plan):
        problems.append(f"code-plan.md: unfilled placeholder {line}")

    brief_reqs = requirements(brief)
    plan_reqs = requirements(plan)
    for req in sorted(brief_reqs - plan_reqs):
        problems.append(f"code-plan.md: brief requirement {req} is not cited")

    return problems


def check_specs(workspace: Path) -> list[str]:
    problems: list[str] = []
    brief, plan = plan_sections(workspace)
    if not (workspace / "code-plan.md").is_file():
        problems.append("missing code-plan.md")
    rows = feature_rows(plan)
    if not rows:
        problems.append("code-plan.md: Feature List has no Feature row")
    spec_files = specs(workspace)
    if not spec_files:
        problems.append("specs: no Spec files")
        return problems

    by_feature: dict[str, list[Path]] = {}
    for path in spec_files:
        text = read(path)
        declared = spec_feature(text)
        if not declared:
            problems.append(f"{path.name}: missing **Feature:**")
            continue
        by_feature.setdefault(declared, []).append(path)
        if not path.name.startswith(declared):
            problems.append(f"{path.name}: filename does not start with {declared}")
        if rows and declared not in rows:
            problems.append(f"{path.name}: Feature {declared} is not in the Code Plan")
        req = spec_requirement(text)
        if not req:
            problems.append(f"{path.name}: missing **Requirement:**")
        elif brief and req not in requirements(brief):
            problems.append(f"{path.name}: requirement {req} is not in the brief")

        if duplicate_acceptance_sections(text):
            problems.append(f"{path.name}: duplicate Acceptance Criteria sections")
        for heading in SPEC_SECTIONS:
            if not has_heading(text, heading):
                problems.append(f"{path.name}: missing section {heading}")

        criteria = _criterion_lines(text)
        if not criteria:
            problems.append(f"{path.name}: no acceptance criteria")
        seen: set[str] = set()
        for ac, line in criteria:
            if ac in seen:
                problems.append(f"{path.name}: duplicate {ac}")
            seen.add(ac)
            if "demonstrated by" not in line.lower():
                problems.append(f"{path.name}: {ac} has no 'demonstrated by' surface")

        in_fence = False
        for line_number, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                if not in_fence:
                    previous = text.splitlines()[line_number - 2].lower() if line_number > 1 else ""
                    if "prototype-derived" not in previous:
                        problems.append(f"{path.name}: code fence at line {line_number} is not marked prototype-derived")
                in_fence = not in_fence
            if not in_fence and FILE_LINE.search(line):
                problems.append(f"{path.name}: file path at line {line_number}")

        for line in placeholder_lines(text):
            problems.append(f"{path.name}: unfilled placeholder {line}")

    for feature in sorted(set(rows) - set(by_feature)):
        problems.append(f"specs: {feature} has no Spec")
    for feature, paths in sorted(by_feature.items()):
        if len(paths) > 1:
            problems.append(f"specs: {feature} has {len(paths)} Spec files, expected one")

    return problems


@dataclass
class Coverage:
    spec: str
    item: str
    tickets: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    legacy_review: bool = False

    @property
    def status(self) -> str:
        if self.tickets:
            return "covered"
        if self.exclusions:
            return "excluded"
        return "needs independent review" if self.legacy_review else "missing"


def ticket_stories(text: str) -> set[str]:
    body = section(text, "Scope")
    if has_heading(text, "Requirements"):
        body += "\n" + section(text, "What to Build")
    return {
        f"Story {number}"
        for group in STORY_REFERENCE.findall(body)
        for number in re.findall(r"\d+", group)
    }


def check_coverage(
    spec: str,
    text: str,
    owned: list[tuple[Path, str, set[str]]],
    summary: list[Coverage],
) -> list[str]:
    problems: list[str] = []
    if not owned:
        problems.append(f"tickets: {spec} has no ticket")
    stories = re.findall(r"^\s*(\d+)\.\s+\S", section(text, "User Stories"), re.M)
    items = {f"Story {n}": Coverage(spec, f"Story {n}") for n in stories}
    if len(items) != len(stories):
        problems.append(f"{spec}: duplicate User Story number")
    items.update({ac: Coverage(spec, ac) for ac in sorted(spec_criteria(text))})

    # Older tickets could describe the story in prose without recording its number.
    implicit = bool(owned)
    for path, ticket, criteria in owned:
        tid = ticket_id(path) or path.name
        refs = ticket_stories(ticket)
        if refs or not has_heading(ticket, "Requirements"):
            implicit = False
        for item in sorted(criteria | refs):
            if item not in items:
                problems.append(f"{path.name}: {item} is not in {spec}")
            else:
                items[item].tickets.append(tid)
        for line in section(ticket, "Out of Scope").splitlines():
            match = EXCLUDED.fullmatch(line.strip())
            if not match:
                continue
            ac, number, reason = match.groups()
            item = ac.upper() if ac else f"Story {number}"
            if number:
                implicit = False
            reason = reason.lstrip(" \t—–-:：").rstrip()
            if item not in items:
                problems.append(f"{path.name}: {item} is not in {spec}")
            elif not reason or is_placeholder(reason):
                problems.append(f"{path.name}: {item} exclusion has no reason")
            else:
                items[item].exclusions.append(f"{tid} — {reason}")

    for item, row in items.items():
        row.legacy_review = implicit and item.startswith("Story ")
        if row.status == "missing":
            problems.append(f"tickets: {item} in {spec} is not covered and has no exclusion")
        summary.append(row)
    return problems


def check_tickets(workspace: Path, summary: list[Coverage] | None = None) -> list[str]:
    if summary is None:
        summary = []
    problems: list[str] = []
    _, plan = plan_sections(workspace)
    if not (workspace / "code-plan.md").is_file():
        problems.append("missing code-plan.md")
    rows = feature_rows(plan)
    spec_files = specs(workspace)
    if not spec_files:
        problems.append("specs: no Spec files")
    ticket_files = tickets(workspace)
    if not ticket_files:
        problems.append("tickets: no ticket files")

    spec_text: dict[str, str] = {
        path.relative_to(workspace).as_posix(): read(path) for path in spec_files
    }
    owned: dict[str, list[tuple[Path, str, set[str]]]] = {p: [] for p in spec_text}

    ids = {ticket_id(path) for path in ticket_files}
    if None in ids:
        problems.append("tickets: a filename has no TNNN id")
    ids.discard(None)
    if len(ids) != len(ticket_files):
        problems.append("tickets: a TNNN id is used by more than one file")
    graph: dict[str, set[str]] = {}

    for path in ticket_files:
        text = read(path)
        name = path.name
        tid = ticket_id(path)
        first = text.splitlines()[0] if text.splitlines() else ""
        if tid and tid not in first:
            problems.append(f"{name}: title does not name {tid}")

        parent = ticket_parent(text)
        if not parent:
            problems.append(f"{name}: missing **Parent Feature:**")
        elif rows and parent not in rows:
            problems.append(f"{name}: parent {parent} is not in the Code Plan")

        declared_spec = ticket_spec(text)
        if not declared_spec:
            problems.append(f"{name}: missing **Spec:**")
        elif declared_spec not in spec_text:
            problems.append(f"{name}: Spec {declared_spec} does not exist")
        else:
            expected_feature = spec_feature(spec_text[declared_spec])
            if parent and expected_feature and parent != expected_feature:
                problems.append(
                    f"{name}: parent {parent} does not match Spec {declared_spec} ({expected_feature})"
                )

        kind = ticket_type(text)
        if kind is None:
            problems.append(f"{name}: **Type:** must be one of {', '.join(sorted(TICKET_TYPES))}")
        elif kind not in TICKET_TYPES:
            problems.append(f"{name}: unknown type {kind}")

        legacy = has_heading(text, "Requirements")
        headings = TICKET_SECTIONS + LEGACY_TICKET_SECTIONS if legacy else TICKET_SECTIONS
        for heading in headings:
            if not has_heading(text, heading):
                problems.append(f"{name}: missing section {heading}")
            elif not legacy and not section(text, heading).strip():
                problems.append(f"{name}: {heading} is empty")

        if legacy:
            why = section(text, "Why This Is a Separate Ticket")
            if not why.strip() or any(is_placeholder(line) for line in why.splitlines()):
                problems.append(f"{name}: Why This Is a Separate Ticket is empty")
            completion = section(text, "Completion Criteria")
            if not bullets(completion) and "- [ ]" not in completion:
                problems.append(f"{name}: Completion Criteria has no entry")

        covers, reference_problems = ticket_references(text)
        problems.extend(f"{name}: {problem}" for problem in reference_problems)
        if not covers:
            problems.append(f"{name}: covers no acceptance criterion")
        if duplicate_acceptance_sections(text):
            problems.append(f"{name}: duplicate Acceptance Criteria sections")
        elif declared_spec in owned:
            owned[declared_spec].append((path, text, covers))

        blocked = ticket_blocked_by(text)
        if tid:
            graph[tid] = blocked
        for dependency in sorted(blocked - ids):
            problems.append(f"{name}: blocked by {dependency}, which does not exist")
        if tid and tid in blocked:
            problems.append(f"{name}: blocked by itself")

        testing = section(text, "Testing Strategy")
        if not bullets(testing):
            problems.append(f"{name}: Testing Strategy has no entry")
        acceptance = section(text, "Acceptance Criteria")
        if not bullets(acceptance) and "- [ ]" not in acceptance:
            problems.append(f"{name}: Acceptance Criteria has no entry")

        for line in placeholder_lines(text):
            problems.append(f"{name}: unfilled placeholder {line}")

    found_cycle = cycle(graph)
    if found_cycle:
        problems.append(f"tickets: ticket graph has a cycle at {found_cycle}")

    for spec_path, text in spec_text.items():
        if duplicate_acceptance_sections(text):
            problems.append(f"{Path(spec_path).name}: duplicate Acceptance Criteria sections")
            continue
        problems.extend(check_coverage(spec_path, text, owned[spec_path], summary))

    return problems


def check_all(workspace: Path, summary: list[Coverage] | None = None) -> list[str]:
    problems = check_brief(workspace)
    problems.extend(check_plan(workspace))
    spec_problems = check_specs(workspace)
    problems.extend(spec_problems)
    # Both stages check the referenced specs when run independently.
    reported = set(spec_problems)
    problems.extend(p for p in check_tickets(workspace, summary) if p not in reported)

    brief, plan = plan_sections(workspace)
    corpus = plan + "\n" + "\n".join(read(path) for path in specs(workspace))
    for req in sorted(requirements(brief) - requirements(corpus)):
        problems.append(f"{req}: not present in the code plan or a Spec")
    return problems


def check_stage(workspace: Path, stage: str, summary: list[Coverage] | None = None) -> list[str]:
    if stage == "requirement":
        return check_brief(workspace)
    if stage == "code-plan":
        return check_plan(workspace)
    if stage == "specs":
        return check_specs(workspace)
    if stage == "tickets":
        return check_tickets(workspace, summary)
    return check_all(workspace, summary)


def expected_verifications(workspace: Path) -> list[dict]:
    """The verification records a v3 workspace must have, with their input slices."""
    _, plan = plan_sections(workspace)
    rows = feature_rows(plan)
    by_feature = specs_by_feature(workspace)
    expected: list[dict] = [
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
    for feature in sorted(rows):
        paths = by_feature.get(feature, [])
        if len(paths) != 1:
            continue
        spec_path = paths[0].relative_to(workspace).as_posix()
        expected.append(
            {
                "stage": "specs",
                "feature": feature,
                "record": f"metadata/verification/specs/{feature}.md",
                "inputs": ["code-plan.md", spec_path],
            }
        )
        own_tickets = [
            path.relative_to(workspace).as_posix()
            for path in tickets_for_spec(workspace, paths[0])
        ]
        expected.append(
            {
                "stage": "tickets",
                "feature": feature,
                "record": f"metadata/verification/tickets/{feature}.md",
                "inputs": [spec_path, *sorted(own_tickets)],
            }
        )
    return expected


def _bold_value(text: str, key: str) -> str:
    match = re.search(rf"\*\*{re.escape(key)}:\*\*\s*(.+)$", text, re.M)
    return match.group(1).strip().strip("`").strip() if match else ""


def parse_verification(path: Path) -> dict:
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
                name = artifact_rel(match.group(1))
                if name:
                    inputs[name] = match.group(2).lower()
    levels = [
        match
        for match in re.findall(
            r"^\s*[-*]\s*\**\[?(L[123])\]?\**",
            text,
            re.M,
        )
    ]
    return {
        "stage": _bold_value(text, "Stage"),
        "feature": _bold_value(text, "Feature"),
        "verdict": _bold_value(text, "Verdict").lower(),
        "verifier": _bold_value(text, "Verifier"),
        "inputs": inputs,
        "levels": levels,
        "checked": section(text, "Checked").strip(),
        "findings": section(text, "Findings").strip(),
    }


def check_verifications(
    workspace: Path,
    stage: str | None = None,
    feature: str | None = None,
) -> list[str]:
    problems: list[str] = []
    expected = expected_verifications(workspace)
    if not expected:
        problems.append("verification: cannot derive expected records without a Code Plan")

    selected = [
        item for item in expected
        if (stage is None or item["stage"] == stage)
        and (feature is None or item["feature"] == feature)
    ]
    if not selected:
        problems.append("verification: no expected record matches the selection")

    for item in selected:
        record = workspace / item["record"]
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
        verdict = parsed["verdict"]
        if verdict not in ("pass", "fix", "escalate"):
            problems.append(f"{label}: verdict is {verdict!r}")
        levels = parsed["levels"]
        if verdict == "pass" and any(level in ("L1", "L2") for level in levels):
            problems.append(f"{label}: verdict is pass but has an L1 or L2 finding")
        if verdict == "fix" and (not any(level == "L2" for level in levels) or any(level == "L1" for level in levels)):
            problems.append(f"{label}: verdict is fix but findings are not L2-only")
        if verdict == "escalate" and "L1" not in levels:
            problems.append(f"{label}: verdict is escalate but has no L1 finding")

        want = set(item["inputs"])
        have = set(parsed["inputs"])
        for name in sorted(want - have):
            problems.append(f"{label}: input {name} is missing")
        for name in sorted(have - want):
            problems.append(f"{label}: input {name} is not part of this gate")
        for name in sorted(want & have):
            path = workspace / name
            if not path.is_file():
                problems.append(f"{label}: input {name} does not exist")
            elif digest(path) != parsed["inputs"][name]:
                problems.append(f"{label}: input hash mismatch for {name}")

    actual = {
        path.relative_to(workspace).as_posix()
        for pattern in ("metadata/verification/*.md", "metadata/verification/*/*.md")
        for path in workspace.glob(pattern)
    }
    expected_paths = {item["record"] for item in expected}
    for name in sorted(actual - expected_paths):
        problems.append(f"verification: unexpected record {name}")
    return problems


def check_report(workspace: Path) -> list[str]:
    problems: list[str] = []
    path = workspace / "reports" / "consistency-report.md"
    if not path.is_file():
        problems.append("missing reports/consistency-report.md")
        return problems
    text = read(path)
    result = section(text, "Result").strip()
    if not result:
        problems.append("consistency-report.md: missing Result")
    elif "BLOCKED" in result or "CANNOT REVIEW" in result:
        problems.append("consistency-report.md: Result is not PASS")
    elif "PASS" not in result:
        problems.append("consistency-report.md: Result is not PASS")
    findings = section(text, "Findings")
    for line in findings.splitlines():
        if re.search(r"\[blocking\]", line, re.I):
            problems.append(f"consistency-report.md: open blocking finding {line.strip()}")
            break
    return problems


def workspace_inventory(workspace: Path) -> set[str]:
    names = {
        "requirement-brief.md",
        "code-plan.md",
        "reports/consistency-report.md",
    }
    names |= {path.relative_to(workspace).as_posix() for path in specs(workspace)}
    names |= {path.relative_to(workspace).as_posix() for path in tickets(workspace)}
    return names
