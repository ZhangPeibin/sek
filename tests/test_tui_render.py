from __future__ import annotations

from pathlib import Path

import pytest

from sek.tui import render


def summary(**overrides) -> dict:
    data = {
        "workspaces": 2,
        "by_status": {
            "done": 1,
            "invalid-done": 0,
            "in-progress": 1,
            "invalid": 0,
        },
        "attention": 1,
        "features": 2,
        "tickets": 2,
        "published_issues": 1,
    }
    data.update(overrides)
    return data


def stage(stage_id: str, status: str) -> dict:
    return {"id": stage_id, "status": status}


def alpha_workspace(**overrides) -> dict:
    data = {
        "slug": "alpha",
        "title": "Alpha requirement",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": {
            "kind": "approval",
            "stage": "tickets",
            "message": "Plan is ready for approval",
        },
        "stages": [
            stage("requirement", "approved"),
            stage("code-plan", "verified"),
            stage("specs", "verified"),
            stage("tickets", "awaiting-approval"),
            stage("final-check", "pending"),
        ],
        "features": [
            {
                "id": "F001",
                "title": "Alpha feature",
                "spec_ready": True,
                "tickets": ["T001"],
            }
        ],
        "tickets": [
            {
                "id": "T001",
                "title": "Alpha ticket",
                "feature": "F001",
                "status": "done",
                "blocked_by": [],
                "acceptance": {"checked": 2, "total": 2},
                "issue": 12,
            }
        ],
        "published": {
            "repo": "ZhangPeibin/sek",
            "issues": [{"kind": "ticket", "id": "T001", "number": 12}],
            "problems": [],
        },
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(overrides)
    return data


def beta_workspace(**overrides) -> dict:
    data = {
        "slug": "beta",
        "title": "Beta requirement",
        "requirement": "REQ-002",
        "status": "done",
        "current_stage": "done",
        "attention": None,
        "stages": [stage("requirement", "approved")],
        "features": [
            {
                "id": "F002",
                "title": "Beta feature",
                "spec_ready": False,
                "tickets": ["T002"],
            }
        ],
        "tickets": [
            {
                "id": "T002",
                "title": "Beta ticket",
                "feature": "F002",
                "status": "pending",
                "blocked_by": ["T001"],
                "acceptance": {"checked": 0, "total": 2},
                "issue": None,
            }
        ],
        "published": None,
        "updated_at": "2026-12-17T09:00:00Z",
    }
    data.update(overrides)
    return data


def sample_data() -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(),
        "workspaces": [alpha_workspace(), beta_workspace()],
    }


def screen(data: dict | None = None, **kwargs) -> str:
    options = {
        "project": "/tmp/project",
        "selected_slug": "alpha",
        "width": 140,
        "height": 40,
    }
    options.update(kwargs)
    return render.plain_text(render.render_screen(sample_data() if data is None else data, **options))


@pytest.mark.parametrize(
    ("status", "style"),
    [
        ("done", "green"),
        ("approved", "green"),
        ("verified", "green"),
        ("in-progress", "blue"),
        ("awaiting-approval", "yellow"),
        ("needs-attention", "red"),
        ("invalid", "gray"),
        ("invalid-done", "gray"),
        ("pending", "gray"),
    ],
)
def test_status_style_mapping(status: str, style: str) -> None:
    assert render.status_style(status) == style


def test_project_status_aggregation() -> None:
    data = sample_data()
    assert render.project_status(data) == "awaiting-approval"

    done_only = {"workspaces": [beta_workspace()]}
    assert render.project_status(done_only) == "done"
    assert render.project_status({"workspaces": []}) == "empty"
    assert render.project_status({"workspaces": [beta_workspace(status="invalid")]}) == "invalid"
    attention = beta_workspace(
        status="in-progress",
        attention={"kind": "verification", "stage": "specs", "message": "failed"},
    )
    assert render.project_status({"workspaces": [attention]}) == "needs-attention"
    in_progress = beta_workspace(status="in-progress")
    assert render.project_status({"workspaces": [in_progress]}) == "in-progress"


def test_header_and_overview_show_required_counts_and_time() -> None:
    text = screen()
    first_three = text.splitlines()[:3]
    joined = "\n".join(first_three)
    assert "/tmp/project" in joined
    assert "awaiting-approval" in joined
    assert "[r] Refresh" in joined
    assert "updated 2026-12-17T10:00:00Z" in joined
    assert "Overview" in joined
    assert "workspaces 2" in joined
    assert "done 1" in joined
    assert "in-progress 1" in joined
    assert "attention 1" in joined
    assert "features 2" in joined
    assert "tickets 2" in joined
    assert "published 1" in joined


def test_header_and_overview_span_colors() -> None:
    lines = render.render_screen(
        sample_data(), project="/tmp/project", selected_slug="alpha", width=140, height=30
    )
    header = lines[0]
    assert any(span.text == "awaiting-approval" and span.style == "yellow" for span in header)
    metrics = lines[2]
    assert any(span.text == "1" and span.style == "green" for span in metrics)
    assert any(span.text == "1" and span.style == "blue" for span in metrics)


def test_sidebar_and_workspace_detail() -> None:
    text = screen()
    assert "Workspaces (2)" in text
    assert "● " in text
    assert "alpha" in text
    assert "beta" in text
    assert "Alpha requirement" in text
    assert "REQ-001" in text
    assert "in-progress" in text
    for stage_id in ("requirement", "code-plan", "specs", "tickets", "final-check"):
        assert stage_id in text
    assert "Attention" in text
    assert "approval" in text
    assert "Plan is ready for approval" in text
    assert "Features" in text
    assert "F001" in text
    assert "Alpha feature" in text
    assert "[spec ready]" in text
    assert "T001" in text
    assert "Alpha ticket" in text
    assert "acceptance 2/2" in text
    assert "https://github.com/ZhangPeibin/sek/issues/12" in text


def test_sidebar_status_spans_use_semantic_colors() -> None:
    lines = render.render_screen(
        sample_data(), project="/tmp/project", selected_slug="alpha", width=140, height=30
    )
    sidebar_spans = [
        span
        for line in lines[3:9]
        for span in line[:20]
    ]
    assert any(span.text == "● " and span.style == "blue" for span in sidebar_spans)
    assert any(span.text == "● " and span.style == "green" for span in sidebar_spans)


def test_feature_ticket_rows_for_second_workspace() -> None:
    text = screen(selected_slug="beta")
    assert "Beta requirement" in text
    assert "REQ-002" in text
    assert "F002" in text
    assert "Beta feature" in text
    assert "[spec not ready]" in text
    assert "T002" in text
    assert "Beta ticket" in text
    assert "[pending]" in text
    assert "acceptance 0/2" in text
    assert "blocked by T001" in text
    assert "issues/" not in text
    assert "Attention" not in text


def test_ticket_issue_link_requires_repo_and_number() -> None:
    data = sample_data()
    beta = data["workspaces"][1]
    beta["published"] = {"repo": "ZhangPeibin/sek", "issues": [], "problems": []}
    beta["tickets"][0]["issue"] = 7
    text = screen(data, selected_slug="beta")
    assert "https://github.com/ZhangPeibin/sek/issues/7" in text

    beta["published"] = {"repo": "", "issues": [], "problems": []}
    text = screen(data, selected_slug="beta")
    assert "https://github.com" not in text
    assert "issue #7" in text

    beta["published"] = {"repo": "ZhangPeibin/sek", "issues": [], "problems": []}
    beta["tickets"][0]["issue"] = None
    text = screen(data, selected_slug="beta")
    assert "issue" not in text.lower()


def test_empty_workspaces_and_empty_feature_ticket_sections() -> None:
    empty = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(
            workspaces=0,
            by_status={"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            attention=0,
            features=0,
            tickets=0,
            published_issues=0,
        ),
        "workspaces": [],
    }
    text = screen(empty, selected_slug=None)
    assert "No planning workspaces in this project." in text
    assert "workspaces 0" in text

    workspace = beta_workspace(features=[], tickets=[])
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(
            workspaces=1,
            by_status={"done": 1, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            attention=0,
            features=0,
            tickets=0,
            published_issues=0,
        ),
        "workspaces": [workspace],
    }
    text = screen(data, selected_slug="beta")
    assert "(no features)" in text
    assert "(no tickets)" in text


def test_error_and_sanitization_are_inert() -> None:
    workspace = alpha_workspace(
        title="\x1b[31mRed\x1b[0m title",
        attention={"kind": "approval", "stage": "tickets", "message": "bad\x07message"},
        features=[
            {
                "id": "F001",
                "title": "Feat\x1b[2Jure",
                "spec_ready": True,
                "tickets": ["T001"],
            }
        ],
        tickets=[
            {
                "id": "T001",
                "title": "Tick\rmeta",
                "feature": "F001",
                "status": "done",
                "blocked_by": [],
                "acceptance": {"checked": 2, "total": 2},
                "issue": 12,
            }
        ],
    )
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(),
        "workspaces": [workspace],
    }
    text = screen(data, error="load \x1b[31mfailed\x07")
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "\r" not in text
    assert "Status error" in text
    assert "load  [31mfailed" in text
    assert "[31mRed" in text
    assert "bad message" in text
    assert "Feat [2Jure" in text
    assert "Tick meta" in text


def test_narrow_and_short_terminals_render_without_crashing() -> None:
    for width in (1, 2, 3, 4, 10, 20, 40):
        for height in (1, 2, 3, 4, 6, 10):
            lines = render.render_screen(
                sample_data(),
                project="/tmp/project",
                selected_slug="alpha",
                width=width,
                height=height,
            )
            assert len(lines) == height
            for line in lines:
                assert render.display_width("".join(span.text for span in line)) == width


def test_scroll_and_detail_content_height() -> None:
    workspace = alpha_workspace()
    workspace["stages"] = [stage(f"stage-{index}", "pending") for index in range(30)]
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(),
        "workspaces": [workspace],
    }
    assert render.main_height(14) == 10
    content = render.detail_lines(data, "alpha")
    top = screen(data, scroll=0, height=14)
    later = screen(data, scroll=8, height=14)
    assert top != later
    assert "stage-0" in top
    assert "stage-0" not in later
    assert "stage-1" in later
    beyond = screen(data, scroll=10_000, height=14)
    assert "stage-0" not in beyond
    assert len(content) > 30


def test_plain_text_and_display_width() -> None:
    assert render.display_width("abc") == 3
    assert render.display_width("中文") == 4
    assert render.plain_text([[render.Span("a"), render.Span("b")]]) == "ab"
    assert render.clip_text("中文abc", 5) == "中文a"
    assert render.plain_text([render.clip_spans([render.Span("中"), render.Span("x")], 1)]) == " "
    assert render.plain_text([render.clip_spans([render.Span("a中"), render.Span("b")], 2)]) == "a "


def test_selected_workspace_with_control_character_slug_stays_selected() -> None:
    workspace = beta_workspace(slug="be\x1bta", status="in-progress")
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(workspaces=1, attention=0),
        "workspaces": [workspace],
    }
    lines = render.sidebar_lines(data, workspace["slug"])
    selected_lines = [line for line in lines if any(span.text.startswith("▶") for span in line)]
    assert len(selected_lines) == 1
    assert any(span.style == "selected" for span in selected_lines[0])
    assert any("be ta" in span.text for span in selected_lines[0])
