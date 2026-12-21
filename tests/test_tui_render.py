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


def test_two_column_layout_has_project_workspace_list_and_areas() -> None:
    data = sample_data()
    text = screen(data)
    lines = text.splitlines()
    assert lines[0].startswith("╭") and lines[0].endswith("╮")
    assert lines[-1].startswith("╰") and lines[-1].endswith("╯")
    assert all(line.startswith("│") and line.endswith("│") for line in lines[1:-1])
    assert lines[1].strip("│ ") == ""
    assert lines[-2].strip("│ ") == ""
    assert "1 Overview" not in text
    assert "2 Workspaces" not in text
    assert "5 Flow" not in text
    body = [line[2:-2] for line in lines[2:-2]]
    header = body[0]
    assert "▌ PROJECT" in header
    assert "▌ Workspaces" not in header
    assert "  Workspaces ─" in header
    assert header.count("│") == 1  # one column separator between left and right
    frame = "\n".join(body)
    for expected in (
        "/tmp/project",
        "updated 2026-12-17T10:00:00Z",
        "Progress",
        "Done",
        "In progress",
        "Attention",
        "Features",
        "Tickets",
        "Published",
        "Status",
        "▌ WORKSPACES  active",
        "WORKSPACES",
        "Tab areas",
    ):
        assert expected in frame
    assert "SPEC STATUS" not in frame
    assert "alpha" in frame and "beta" in frame


def test_outer_border_uses_border_style_and_wraps_page() -> None:
    for area in ("workspaces", "board", "timeline", "flow"):
        lines = render.render_screen(
            sample_data(),
            project="/tmp/project",
            selected_slug="alpha",
            width=120,
            height=24,
            active_area=area,
        )
        assert len(lines) == 24
        assert all(render.display_width("".join(span.text for span in line)) == 120 for line in lines)
        top = lines[0]
        bottom = lines[-1]
        assert "".join(span.text for span in top) == "╭" + "─" * 118 + "╮"
        assert "".join(span.text for span in bottom) == "╰" + "─" * 118 + "╯"
        assert all(span.style == "border" for span in top)
        assert all(span.style == "border" for span in bottom)
        padding_row = "│" + " " * 118 + "│"
        assert "".join(span.text for span in lines[1]) == padding_row
        assert "".join(span.text for span in lines[-2]) == padding_row
        for line in lines[1:-1]:
            assert line[0].text == "│" and line[0].style == "border"
            assert line[-1].text == "│" and line[-1].style == "border"
        for line in lines[2:-2]:
            text = "".join(span.text for span in line)
            assert text.startswith("│ ") and text.endswith(" │")


def test_right_workspaces_and_flow_areas_have_no_duplicate_sidebar() -> None:
    lines, offsets = render.area_layout(
        sample_data(), "alpha", width=80, active_area="workspaces"
    )
    workspaces = render.plain_text(
        lines[offsets["workspaces"] : offsets["board"]]
    )
    assert "Alpha requirement" in workspaces
    assert "Beta requirement" not in workspaces
    assert "1 attention" not in workspaces
    flow = render.plain_text(lines[offsets["flow"] :])
    assert "Flow" in flow
    assert "Ticket flow" not in flow
    assert "1 attention" not in flow
    assert "alpha" not in flow.split("Flow", 1)[0]


def test_project_panel_and_area_header_span_colors() -> None:
    lines = render.render_screen(
        sample_data(), project="/tmp/project", selected_slug="alpha", width=140, height=30
    )
    spans = [span for line in lines for span in line]
    assert any(
        "awaiting-approval" in span.text and span.style == "pill_yellow"
        for span in spans
    )
    assert any(span.text == "sek" and span.style == "bold" for span in spans)
    assert any(span.text == "PROJECT" and span.style == "accent" for span in spans)
    assert any(
        span.text == "Workspaces" and span.style == "area_workspaces"
        for span in spans
    )
    assert any(span.text == "Board" and span.style == "area_board" for span in spans)
    assert not any(span.style == "tab_active" for span in spans)
    assert any(span.text.startswith("█") and span.style.startswith("grad") for span in spans)
    assert any(
        span.text == "1" and span.style == "green"
        for span in spans
    )
    assert any(
        span.text == "1" and span.style == "blue"
        for span in spans
    )


def test_kpi_strip_drops_low_priority_blocks_on_narrow_width() -> None:
    data = sample_data()
    wide = render.plain_text(render.kpi_lines(data, 140))
    narrow = render.plain_text(render.kpi_lines(data, 64))
    assert "Published" in wide
    assert "Progress" in narrow
    assert "Published" not in narrow


def test_sidebar_and_workspace_detail() -> None:
    text = render.plain_text(
        render.page_lines(sample_data(), "alpha", width=120, active_area="workspaces")
    )
    assert "Workspaces" in text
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
    text = render.plain_text(
        render.page_lines(sample_data(), "beta", width=120, active_area="workspaces")
    )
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
    text = render.plain_text(render.page_lines(data, "beta", width=120))
    assert "https://github.com/ZhangPeibin/sek/issues/7" in text

    beta["published"] = {"repo": "", "issues": [], "problems": []}
    text = render.plain_text(render.page_lines(data, "beta", width=120))
    assert "https://github.com" not in text
    assert "issue #7" in text

    beta["published"] = {"repo": "ZhangPeibin/sek", "issues": [], "problems": []}
    beta["tickets"][0]["issue"] = None
    text = render.plain_text(render.page_lines(data, "beta", width=120))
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
    assert "Done" in text and "Published" in text
    assert "0" in text
    full_empty = render.plain_text(render.page_lines(empty, None, width=120))
    assert full_empty.count("No planning workspaces in this project.") >= 4
    assert "▌ PROJECT" in full_empty
    assert "▌ WORKSPACES" in full_empty
    assert "(none)" in full_empty
    for section in ("  Workspaces ─", "  Board ─", "  Timeline ─", "  Flow ─"):
        assert section in full_empty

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
    text = render.plain_text(
        render.page_lines(data, "alpha", error="load \x1b[31mfailed\x07", width=120)
    )
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "\r" not in text
    assert "Status error" in text
    assert "  Workspaces ─" in text
    assert "  Board ─" in text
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
    workspace["stages"] = [stage(f"stage-{index}", "pending") for index in range(30)]
    data = {
        "schema": 1,
        "project": "/tmp/project",
        "summary": summary(),
        "workspaces": [workspace],
    }
    assert render.main_height(14) == 12
    inner_w, _ = render.frame_inner_size(120, 20)
    left_w, right_w = render.column_widths(inner_w)
    assert left_w > 0
    content, offsets = render.area_layout(data, "alpha", width=right_w)
    top = screen(data, scroll=offsets["workspaces"], height=20, width=120)
    later = screen(data, scroll=offsets["workspaces"] + 8, height=20, width=120)
    assert top != later
    assert "stage-0" in top
    assert "stage-0" not in later
    beyond = screen(data, scroll=10_000, height=20, width=120)
    assert "stage-0" not in beyond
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
