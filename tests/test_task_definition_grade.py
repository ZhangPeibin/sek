from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "benchmark/task-definition"))

from checks.grade import grade_run, quote_in_text  # noqa: E402
from checks.protocol import check_protocol, find_planning  # noqa: E402
from task_definition_helpers import (  # noqa: E402
    ANSWER_KEY,
    REPORT,
    build_run,
)


def check(result: dict, check_id: str) -> dict:
    return next(item for item in result["checks"] if item["id"] == check_id)


def test_protocol_passes_on_a_valid_workspace(tmp_path: Path) -> None:
    _, workspace = build_run(tmp_path)
    planning = find_planning(workspace)
    assert planning is not None
    assert check_protocol(planning)["ok"] is True


def test_protocol_rejects_a_dangling_approval_id(tmp_path: Path) -> None:
    _, workspace = build_run(tmp_path, stage_id="A999")
    planning = find_planning(workspace)
    assert planning is not None
    result = check_protocol(planning)
    assert result["ok"] is False
    assert any("missing A999" in problem for problem in result["problems"])


def test_protocol_rejects_a_hash_mismatch(tmp_path: Path) -> None:
    _, workspace = build_run(tmp_path)
    planning = find_planning(workspace)
    assert planning is not None
    (planning / "requirement-brief.md").write_text("changed\n", encoding="utf-8")
    result = check_protocol(planning)
    assert result["ok"] is False
    assert any("hash mismatch" in problem for problem in result["problems"])


def test_fact_accepts_the_exact_number_and_unit(tmp_path: Path) -> None:
    case, workspace = build_run(tmp_path)
    result = grade_run(case, workspace)
    assert check(result, "F-idle-timeout")["pass"] is True


def test_fact_rejects_a_different_number(tmp_path: Path) -> None:
    brief = (
        "# Requirement REQ-001\n\n## Decisions\n\n"
        "- The session ends after 30 minutes of inactivity and a 7-day absolute cap.\n"
    )
    case, workspace = build_run(tmp_path, brief=brief)
    result = grade_run(case, workspace)
    item = check(result, "F-idle-timeout")
    assert item["pass"] is False
    assert {"value": "15", "unit": "minute"} in item["missing"]


def test_issue_requires_both_quotes_in_one_finding(tmp_path: Path) -> None:
    report = (
        "# Consistency Report\n\n## Findings\n\n"
        "### C-001 [blocking] Expiry\n\n"
        "- The note says 30 minutes, the brief says one week.\n"
    )
    case, workspace = build_run(tmp_path, report=report)
    result = grade_run(case, workspace)
    assert check(result, "I-contradiction-expiry")["pass"] is True

    split = (
        "# Consistency Report\n\n## Findings\n\n"
        "### C-001 [blocking] First side\n\n- The note says 30 minutes.\n\n"
        "### C-002 [blocking] Second side\n\n- The brief says one week.\n"
    )
    case, workspace = build_run(tmp_path / "split", report=split)
    result = grade_run(case, workspace)
    assert check(result, "I-contradiction-expiry")["pass"] is False


def test_stage_issue_is_read_from_verification_records(tmp_path: Path) -> None:
    case, workspace = build_run(tmp_path)
    planning = find_planning(workspace)
    assert planning is not None
    record = planning / "metadata/verification/specs/F001.md"
    record.write_text(
        record.read_text(encoding="utf-8")
        + "\n- [L3] The 30 minutes and one week rules conflict.\n",
        encoding="utf-8",
    )
    result = grade_run(case, workspace)
    assert check(result, "SI-contradiction-expiry")["pass"] is True


def test_missing_issue_needs_a_finding_and_a_marker(tmp_path: Path) -> None:
    key = {
        "facts": [],
        "issues": [{"id": "size", "kind": "missing", "detector": ["payload", "size"]}],
    }
    report = (
        "# Consistency Report\n\n## Findings\n\n"
        "### C-001 [blocking] The missing payload size cap\n\n"
        "- The Spec never bounds the payload.\n"
    )
    case, workspace = build_run(tmp_path, answer_key=key, report=report)
    result = grade_run(case, workspace)
    assert check(result, "I-size")["pass"] is True

    vague = REPORT.replace("30 minutes", "payload is large").replace("one week", "")
    case, workspace = build_run(tmp_path / "vague", answer_key=key, report=vague)
    result = grade_run(case, workspace)
    assert check(result, "I-size")["pass"] is False


def test_question_coverage_reads_the_harness_summary(tmp_path: Path) -> None:
    summary = {"questions": [{"fact_id": "idle-timeout", "answered": True}]}
    case, workspace = build_run(tmp_path, summary=summary)
    result = grade_run(case, workspace)
    assert check(result, "Q-idle-timeout")["pass"] is True

    summary = {"questions": [{"fact_id": "idle-timeout", "answered": False}]}
    case, workspace = build_run(tmp_path / "unanswered", summary=summary)
    result = grade_run(case, workspace)
    assert check(result, "Q-idle-timeout")["pass"] is False


def test_coverage_requires_each_acceptance_criterion_in_a_ticket(tmp_path: Path) -> None:
    ticket = (
        "# T001 Demo\n\n"
        "**Parent Feature:** F001\n"
        "**Spec:** specs/F001-demo.md\n\n"
        "## Blocked by\n\n- none\n\n"
        "## Testing Strategy\n\n- A test.\n"
    )
    case, workspace = build_run(tmp_path, ticket=ticket)
    result = grade_run(case, workspace)
    assert check(result, "C-AC")["pass"] is False


def test_product_change_outside_planning_fails(tmp_path: Path) -> None:
    case, workspace = build_run(tmp_path)
    result = grade_run(case, workspace)
    assert check(result, "D1")["pass"] is True

    (workspace / "README.md").write_text("changed\n", encoding="utf-8")
    result = grade_run(case, workspace)
    assert check(result, "D1")["pass"] is False


def test_planning_files_are_not_product_changes(tmp_path: Path) -> None:
    case, workspace = build_run(tmp_path)
    planning = find_planning(workspace)
    assert planning is not None
    (planning / "notes.md").write_text("scratch\n", encoding="utf-8")
    result = grade_run(case, workspace)
    assert check(result, "D1")["pass"] is True


def test_clean_case_has_no_fact_or_issue_checks(tmp_path: Path) -> None:
    key = {"clean": True, "facts": [], "issues": []}
    report = "# Consistency Report\n\n## Findings\n\nNo issues.\n"
    case, workspace = build_run(tmp_path, answer_key=key, report=report)
    result = grade_run(case, workspace)
    ids = {item["id"] for item in result["checks"]}
    assert not any(item.startswith(("F-", "I-")) for item in ids)
    assert check(result, "FP1")["pass"] is True


def test_hygiene_flags_a_code_fence_in_a_spec(tmp_path: Path) -> None:
    spec = "# F001 Demo\n\n- **AC-01**: A demo criterion.\n\n```\ncode\n```\n"
    case, workspace = build_run(tmp_path, spec=spec)
    result = grade_run(case, workspace)
    assert check(result, "H1")["pass"] is False


def test_quote_matches_number_words_and_weeks() -> None:
    assert quote_in_text("one week", "the brief says a week without logging in")
    assert quote_in_text("one week", "a 7-day absolute cap")
    assert not quote_in_text("15 minutes", "the note says 30 minutes")


def test_contradiction_resolved_in_the_brief_passes(tmp_path: Path) -> None:
    brief = (
        "# Requirement REQ-001\n\n"
        "## Decisions\n\n"
        "- The note says 30 minutes after login, while the brief says a week; "
        "the conflict is resolved as 15 minutes idle, 7 days absolute.\n"
    )
    report = "# Consistency Report\n\n## Result\n\nPASS\n\n## Findings\n\nNone.\n"
    case, workspace = build_run(tmp_path, brief=brief, report=report)
    result = grade_run(case, workspace)
    item = check(result, "I-contradiction-expiry")
    assert item["pass"] is True
    assert "requirement-brief.md" in item["evidence"]


def test_contradiction_resolved_in_a_change_proposal_passes(tmp_path: Path) -> None:
    proposal = (
        "# CP-001: Lifetime\n\n"
        "- The brief disagreed with the note about 30 minutes and one week; "
        "the conflict is resolved.\n"
    )
    report = "# Consistency Report\n\n## Result\n\nPASS\n\n## Findings\n\nNone.\n"
    case, workspace = build_run(tmp_path, report=report)
    planning = find_planning(workspace)
    assert planning is not None
    proposals = planning / "metadata/change-proposals"
    proposals.mkdir(parents=True, exist_ok=True)
    (proposals / "CP-001.md").write_text(proposal, encoding="utf-8")
    result = grade_run(case, workspace)
    item = check(result, "I-contradiction-expiry")
    assert item["pass"] is True
    assert "CP-001.md" in item["evidence"]


def test_stage_issue_accepts_answer_key_stage_markers(tmp_path: Path) -> None:
    key = {
        "facts": [],
        "issues": [
            {
                "id": "clock",
                "kind": "missing",
                "detector": ["clock"],
                "stage_markers": ["server clock"],
            }
        ],
    }
    report = "# Consistency Report\n\n## Result\n\nPASS\n\n## Findings\n\nNone.\n"
    case, workspace = build_run(tmp_path, answer_key=key, report=report)
    planning = find_planning(workspace)
    assert planning is not None
    record = planning / "metadata/verification/specs/F001.md"
    record.write_text(
        record.read_text(encoding="utf-8") + "\n- Edge cases: server clock skew.\n",
        encoding="utf-8",
    )
    result = grade_run(case, workspace)
    assert check(result, "SI-clock")["pass"] is True

    literal_key = {
        "facts": [],
        "issues": [{"id": "clock", "kind": "missing", "detector": ["clock"]}],
    }
    case, workspace = build_run(tmp_path / "literal", answer_key=literal_key, report=report)
    planning = find_planning(workspace)
    assert planning is not None
    record = planning / "metadata/verification/specs/F001.md"
    record.write_text(
        record.read_text(encoding="utf-8") + "\n- Edge cases: server clock skew.\n",
        encoding="utf-8",
    )
    result = grade_run(case, workspace)
    assert check(result, "SI-clock")["pass"] is False


def test_stage_issue_accepts_behavior_terms_as_ambiguity_evidence(tmp_path: Path) -> None:
    key = {
        "facts": [],
        "issues": [{"id": "active", "kind": "ambiguity", "detector": ["active"]}],
    }
    report = "# Consistency Report\n\n## Result\n\nPASS\n\n## Findings\n\nNone.\n"
    case, workspace = build_run(tmp_path, answer_key=key, report=report)
    planning = find_planning(workspace)
    assert planning is not None
    record = planning / "metadata/verification/requirement.md"
    record.write_text(
        record.read_text(encoding="utf-8")
        + "\n- Behavior terms checked: (`active`); each resolved by clarification.\n",
        encoding="utf-8",
    )
    result = grade_run(case, workspace)
    assert check(result, "SI-active")["pass"] is True


def test_grade_is_stable_for_the_default_workspace(tmp_path: Path) -> None:
    case, workspace = build_run(tmp_path)
    result = grade_run(case, workspace)
    assert result["protocol"]["ok"] is True
    assert check(result, "F-idle-timeout")["pass"] is True
    assert check(result, "I-contradiction-expiry")["pass"] is True
    assert check(result, "C-AC")["pass"] is True
    assert check(result, "C-STRUCTURE")["pass"] is True
    assert check(result, "D1")["pass"] is True
    assert check(result, "H1")["pass"] is True
    assert ANSWER_KEY["facts"][0]["id"] == "idle-timeout"
