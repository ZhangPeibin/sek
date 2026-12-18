from __future__ import annotations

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
        ("invalid", "red"),
        ("invalid-done", "red"),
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


def test_header_tabs_and_overview_panel_are_flat() -> None:
    data = sample_data()
    text = screen(data, view="overview")
    lines = text.splitlines()
    top_bar = lines[0]
    assert "/tmp/project" in top_bar
    assert "awaiting-approval" in top_bar
    assert "updated 2026-12-17T10:00:00Z" in top_bar
    assert "auto 5s" in top_bar
    assert "╭" not in top_bar and "│" not in top_bar
    tabs = lines[1]
    for label in ("1 Overview", "2 Workspaces", "3 Board", "4 Timeline", "5 Flow"):
        assert label in tabs
    assert lines[2].strip() == ""
    content = "\n".join(lines[3:])
    assert "Overall progress" in content
    assert "Workspace / Title" in content
    assert "Progress / Tickets" in content
    assert "╭─ Overall progress" in content
    assert "╭─ Workspace status" not in content
    assert "per workspace" in content


def test_main_area_is_flat_with_single_divider() -> None:
    lines = render.render_screen(
        sample_data(), project="/tmp/project", selected_slug="alpha", width=120, height=20
    )
    texts = render.plain_text(lines).splitlines()
    assert len(texts) == 20
    assert all(render.display_width(text) == 120 for text in texts)
    assert texts[2].strip() == ""
    assert texts[18].strip() == ""
    body = texts[3:18]
    assert all("│" in text for text in body)
    assert all(text.count("│") == 1 for text in body)
    assert not any(text.startswith(("╭", "╰")) for text in body)
    divider_columns = {
        render.display_width(text.split("│", 1)[0]) for text in body
    }
    assert len(divider_columns) == 1
    assert divider_columns != {0}


def test_header_tabs_and_badge_span_colors() -> None:
    lines = render.render_screen(
        sample_data(), project="/tmp/project", selected_slug="alpha", width=140, height=30
    )
    header = lines[0]
    assert any("awaiting-approval" in span.text and span.style == "pill_yellow" for span in header)
    assert any(span.text == "s" and span.style == "grad1" for span in header)
    tabs = lines[1]
    assert any(span.text == "2 Workspaces" and span.style == "tab_active" for span in tabs)
    assert any(span.text == "1 Overview" and span.style == "tab" for span in tabs)
    overview = render.overview_lines(sample_data(), "alpha", width=140)
    assert any(span.style.startswith("grad") for line in overview for span in line)
    badge = render.status_badge_spans("in-progress", "in-progress")
    assert badge[0].style == "pill_blue"
    plain = render.status_badge_spans("done", "done")
    assert plain[0].style == "green"
    assert not any(span.style.startswith("pill_") for span in plain)


def test_overview_narrow_switches_to_two_line_rows() -> None:
    lines = render.render_screen(
        sample_data(),
        project="/tmp/project",
        selected_slug="alpha",
        width=70,
        height=20,
        view="overview",
    )
    text = render.plain_text(lines)
    assert "Overall progress" in text
    assert "Workspace / Title" not in text
    assert "alpha" in text and "Alpha requirement" in text
    assert "60%" in text
    assert "1/1 tickets" in text


def test_sidebar_and_workspace_detail() -> None:
    text = screen()
    assert "Workspaces" in text
    assert "alpha" in text
    assert "beta" in text
    assert "Alpha requirement" in text
    assert "REQ-001" in text
    assert "in-progress" in text
    for stage_name in ("Requirement", "Code Plan", "Specs", "Tickets", "Final Check"):
        assert stage_name in text
    assert "Workflow" in text
    assert "Attention" in text
    assert "approval" in text
    assert "Plan is ready for approval" in text
    assert "Features" in text
    assert "F001" in text
    assert "Alpha feature" in text
    assert "[spec ready]" in text
    assert "T001" in text
    assert "Alpha ticket" in text
    assert "2/2" in text
    assert "https://github.com/ZhangPeibin/sek/issues/12" in text
    assert "╭─ F001" not in text


def test_sidebar_status_and_selection_use_tokens() -> None:
    lines = render.sidebar_lines(sample_data(), "beta", width=32)
    selected = [line for line in lines if any(span.style == "selected" for span in line)]
    assert selected
    assert all(span.style == "selected" for span in selected[0])
    beta_header = [line for line in lines if "Awaiting approval" in "".join(s.text for s in line)]
    assert beta_header
    summary = "".join(span.text for line in lines for span in line)
    assert "1 attention" in summary


def test_feature_ticket_rows_for_second_workspace() -> None:
    text = screen(selected_slug="beta")
    assert "Beta requirement" in text
    assert "REQ-002" in text
    assert "F002" in text
    assert "Beta feature" in text
    assert "[spec not ready]" in text
    assert "T002" in text
    assert "Beta ticket" in text
    assert "0/2" in text
    assert "blocked by T001" in text
    assert "issues/" not in text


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
    assert "Normal" not in text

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


@pytest.mark.parametrize(
    ("width", "height"),
    [(width, height) for width in (1, 2, 3, 4, 10, 20, 40) for height in (1, 2, 3, 4, 6, 10)],
)
def test_narrow_and_short_terminals_render_without_crashing(width: int, height: int) -> None:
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
    workspace = alpha_workspace(attention=None)
    workspace["features"] = [
        {
            "id": f"F{index:03d}",
            "title": f"Feature {index}",
            "spec_ready": True,
            "tickets": [f"T{index:03d}"],
        }
        for index in range(12)
    ]
    workspace["tickets"] = [
        {
            "id": f"T{index:03d}",
            "title": f"Ticket {index}",
            "feature": f"F{index:03d}",
            "status": "pending",
            "blocked_by": [],
            "acceptance": {"checked": 0, "total": 2},
            "issue": None,
        }
        for index in range(12)
    ]
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(),
        "workspaces": [workspace],
    }
    assert render.main_height(14) == 9
    content = render.detail_lines(data, "alpha", width=100)
    top = screen(data, scroll=0, height=14)
    later = screen(data, scroll=12, height=14)
    assert top != later
    assert "Workflow" in top
    assert "Feature 0" not in top
    assert "Features" in later
    assert "Feature 0" in later
    beyond = screen(data, scroll=10_000, height=14)
    assert "Feature 0" not in beyond
    assert len(content) > 30


def test_feature_rows_are_flat_and_contain_ticket_rows() -> None:
    data = sample_data()
    lines = render.detail_lines(data, "alpha", width=80)
    texts = ["".join(span.text for span in line) for line in lines]
    feature_index = next(i for i, text in enumerate(texts) if "F001  Alpha feature" in text)
    final_index = next(i for i, text in enumerate(texts) if text.startswith("  (!)")) if any(
        text.startswith("  (!)") for text in texts
    ) else len(texts)
    section = texts[feature_index:final_index]
    body = "\n".join(section)
    assert "Alpha feature" in body
    assert "[spec ready]" in body
    assert "Alpha ticket" in body
    assert "2/2" in body
    assert "https://github.com/ZhangPeibin/sek/issues/12" in body
    assert "╭" not in body and "│" not in body
    for text in texts:
        assert render.display_width(text) <= 80


def test_feature_card_with_no_tickets_shows_empty_state() -> None:
    data = sample_data()
    alpha = data["workspaces"][0]
    alpha["features"] = [
        {
            "id": "F001",
            "title": "Empty feature",
            "spec_ready": False,
            "tickets": [],
        }
    ]
    lines = render.detail_lines(data, "alpha", width=80)
    text = render.plain_text(lines)
    assert "Empty feature" in text
    assert "[spec not ready]" in text
    assert "(no tickets)" in text
    assert "╭─ F001" not in text


def test_ticket_without_optional_fields_omits_extra_lines() -> None:
    data = sample_data()
    data["workspaces"][0]["tickets"] = [
        {
            "id": "T001",
            "title": "Minimal ticket",
            "feature": "F001",
            "status": "pending",
            "blocked_by": [],
            "acceptance": None,
            "issue": None,
        }
    ]
    lines = render.detail_lines(data, "alpha", width=80)
    text = render.plain_text(lines)
    assert "Minimal ticket" in text
    assert "acceptance" not in text.lower()
    assert "blocked by" not in text.lower()
    assert "link" not in text.lower()
    assert "issue #" not in text.lower()


def test_attention_highlight_uses_yellow_for_approval_and_red_otherwise() -> None:
    approval = sample_data()
    lines = render.detail_lines(approval, "alpha", width=80)
    attention_spans = [
        span for line in lines for span in line if "Attention" in span.text
    ]
    assert attention_spans
    assert all(span.style == "yellow" for span in attention_spans)
    assert any(
        span.style == "yellow" and "approval" in span.text
        for line in lines
        for span in line
    )

    other = sample_data()
    other["workspaces"][0]["attention"] = {
        "kind": "verification",
        "stage": "specs",
        "message": "Verification failed",
    }
    lines = render.detail_lines(other, "alpha", width=80)
    attention_spans = [
        span for line in lines for span in line if "Attention" in span.text
    ]
    assert attention_spans
    assert all(span.style == "red" for span in attention_spans)
    assert any(
        span.style == "red" and "verification" in span.text
        for line in lines
        for span in line
    )

    absent = render.detail_lines(sample_data(), "beta", width=80)
    assert "Attention" not in render.plain_text(absent)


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
    selected_lines = [
        line for line in lines if any(span.style == "selected" for span in line)
    ]
    assert len(selected_lines) == 1
    assert all(span.style == "selected" for span in selected_lines[0])
    assert any("be ta" in span.text for line in selected_lines for span in line)
