from __future__ import annotations

from sek.tui import render


def workspace(slug: str, status: str = "done", **overrides) -> dict:
    data = {
        "slug": slug,
        "title": f"Title {slug}",
        "requirement": "REQ-001",
        "status": status,
        "current_stage": "done" if status == "done" else "tickets",
        "attention": None,
        "stages": [
            {"id": "requirement", "status": "approved"},
            {"id": "code-plan", "status": "verified"},
            {"id": "specs", "status": "verified"},
            {"id": "tickets", "status": "approved"},
            {"id": "final-check", "status": "approved"},
        ],
        "features": [],
        "tickets": [],
        "published": None,
        "updated_at": "2026-12-17T10:00:00Z",
    }
    data.update(overrides)
    return data


def data(*workspaces: dict) -> dict:
    return {
        "schema": 1,
        "project": "/tmp/project",
        "summary": {
            "workspaces": len(workspaces),
            "by_status": {"done": 0, "invalid-done": 0, "in-progress": 0, "invalid": 0},
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
        "workspaces": list(workspaces),
    }


def text_lines(lines: list[list[render.Span]]) -> list[str]:
    return render.plain_text(lines).splitlines()


def line_with(lines: list[list[render.Span]], needle: str) -> list[render.Span]:
    for line in lines:
        if needle in "".join(span.text for span in line):
            return line
    raise AssertionError(f"no line containing {needle!r}")


def test_sidebar_header_shows_workspaces_and_summary_counts() -> None:
    data_ = data(
        workspace("att-verify", "in-progress", attention={"kind": "verification", "message": "x"}),
        workspace("att-approve", "in-progress", attention={"kind": "approval", "message": "y"}),
        workspace("work", "in-progress"),
        workspace("finished", "done"),
        workspace("broken", "invalid-done"),
    )
    lines = render.sidebar_lines(data_, "work", width=40)
    texts = text_lines(lines)
    assert texts[0].strip() == "Workspaces (5)"
    assert "2 attention" in texts[1]
    assert "3 active" in texts[1]
    assert texts[2].strip() == ""


def test_sidebar_groups_by_priority_and_preserves_order_in_group() -> None:
    data_ = data(
        workspace("done1", "done"),
        workspace("needs1", "in-progress", attention={"kind": "verification"}),
        workspace("invalid1", "invalid"),
        workspace("approve1", "in-progress", attention={"kind": "approval"}),
        workspace("prog1", "in-progress"),
        workspace("done2", "done"),
        workspace("needs2", "in-progress", attention={"kind": "stale"}),
    )
    lines = render.sidebar_lines(data_, "prog1", width=40)
    text = render.plain_text(lines)
    positions = {
        "Invalid": text.index("── Invalid ──"),
        "Needs attention": text.index("── Needs attention ──"),
        "Awaiting approval": text.index("── Awaiting approval ──"),
        "In progress": text.index("── In progress ──"),
        "Done": text.index("── Done ──"),
    }
    assert list(positions) == [
        "Invalid",
        "Needs attention",
        "Awaiting approval",
        "In progress",
        "Done",
    ]
    assert positions["Invalid"] < positions["Needs attention"] < positions["Awaiting approval"] < positions["In progress"] < positions["Done"]
    assert positions["Invalid"] < text.index("invalid1")
    needs = positions["Needs attention"]
    assert needs < text.index("needs1") < text.index("needs2") < positions["Awaiting approval"]
    assert positions["Awaiting approval"] < text.index("approve1") < positions["In progress"]
    assert positions["In progress"] < text.index("prog1") < positions["Done"]
    done = positions["Done"]
    assert done < text.index("done1") < text.index("done2")


def test_sidebar_hides_empty_groups_and_handles_zero_workspaces() -> None:
    only_done = render.sidebar_lines(data(workspace("done1")), "done1", width=40)
    text = render.plain_text(only_done)
    assert "── Done ──" in text
    for hidden in ("── Invalid ──", "── Needs attention ──", "── Awaiting approval ──", "── In progress ──"):
        assert hidden not in text

    empty = render.sidebar_lines(data(), None, width=40)
    empty_text = render.plain_text(empty)
    assert "Workspaces (0)" in empty_text
    assert "0 attention" in empty_text
    assert "0 active" in empty_text
    assert "(none)" in empty_text


def test_sidebar_two_line_row_content_and_width_dependent_counts() -> None:
    ws = workspace(
        "alpha",
        "in-progress",
        requirement="REQ-007",
        attention={"kind": "approval", "message": "Plan is ready"},
        stages=[
            {"id": "requirement", "status": "approved"},
            {"id": "code-plan", "status": "verified"},
            {"id": "specs", "status": "pending"},
            {"id": "tickets", "status": "pending"},
            {"id": "final-check", "status": "pending"},
        ],
        features=[{"id": "F001"}, {"id": "F002"}],
        tickets=[{"id": "T001"}, {"id": "T002"}, {"id": "T003"}],
    )
    lines = render.sidebar_lines(data(ws), "alpha", width=40)
    first = line_with(lines, "alpha")
    joined_first = "".join(span.text for span in first)
    assert "▌ " in joined_first
    assert "● " in joined_first
    assert "! " in joined_first
    assert any(span.text == "● " and span.style == "blue" for span in first)
    assert any(span.text == "! " and span.style == "yellow" for span in first)
    assert any(span.text == "alpha" and span.style == "selected" for span in first)

    second = line_with(lines, "2/5")
    joined_second = "".join(span.text for span in second)
    assert "in-progress · REQ-007 · 2/5" in joined_second
    assert "2F · 3T" in joined_second
    assert any(span.text == "in-progress" and span.style == "blue" for span in second)
    assert any(span.text == "REQ-007" and span.style == "selected" for span in second)

    narrow = render.sidebar_lines(data(ws), "alpha", width=30)
    narrow_text = render.plain_text(narrow)
    assert "2/5" in narrow_text
    assert "2F · 3T" not in narrow_text


def test_sidebar_non_approval_attention_marker_is_red() -> None:
    ws = workspace("alpha", "in-progress", attention={"kind": "verification"})
    lines = render.sidebar_lines(data(ws), None, width=40)
    first = line_with(lines, "alpha")
    assert any(span.text == "! " and span.style == "red" for span in first)


def test_selected_row_highlights_whole_row_and_preserves_semantic_colors() -> None:
    data_ = data(workspace("alpha"), workspace("beta", "in-progress"))
    lines = render.sidebar_lines(data_, "beta", width=40)
    selected = [
        line
        for line in lines
        if any("beta" in span.text or "REQ-001" in span.text for span in line)
    ]
    alpha_line = line_with(lines, "alpha")
    assert alpha_line[0].text == "  "
    assert any(span.text == "alpha" and span.style == "plain" for span in alpha_line)

    beta_lines = [
        line for line in lines if any(span.text == "beta" for span in line)
        or any(span.text == "in-progress" for span in line)
    ]
    assert len(beta_lines) == 2
    for line in beta_lines:
        assert render.display_width("".join(span.text for span in line)) == 40
        assert any(span.style == "selected" for span in line)
        assert all(
            span.style in {"selected", "accent", "green", "blue", "yellow", "red", "gray"}
            for span in line
        )
    assert beta_lines[0][0].text == "▌ "
    assert beta_lines[0][0].style == "accent"
    assert any(span.text == "beta" and span.style == "selected" for span in beta_lines[0])
    assert any(span.text == "● " and span.style == "blue" for span in beta_lines[0])
    assert selected


def test_sidebar_scrolls_to_keep_selection_visible_with_overflow_markers() -> None:
    workspaces = [workspace(f"w{index:02d}", requirement=f"REQ-{index:02d}") for index in range(1, 11)]
    data_ = data(*workspaces)

    middle = render.sidebar_lines(data_, "w05", width=40, height=10)
    middle_text = render.plain_text(middle)
    assert len(middle) == 10
    assert "w05" in middle_text
    assert "REQ-05" in middle_text
    assert "▲ more" in middle_text
    assert "▼ more" in middle_text

    top = render.sidebar_lines(data_, "w01", width=40, height=10)
    top_text = render.plain_text(top)
    assert "w01" in top_text
    assert "▲ more" not in top_text
    assert "▼ more" in top_text

    bottom = render.sidebar_lines(data_, "w10", width=40, height=10)
    bottom_text = render.plain_text(bottom)
    assert "w10" in bottom_text
    assert "REQ-10" in bottom_text
    assert "▲ more" in bottom_text
    assert "▼ more" not in bottom_text

    tall = render.sidebar_lines(data_, "w10", width=40, height=100)
    tall_text = render.plain_text(tall)
    assert "▲ more" not in tall_text
    assert "▼ more" not in tall_text


def test_sidebar_small_height_never_exceeds_capacity() -> None:
    data_ = data(
        workspace("w01"),
        workspace("w02"),
        workspace("w03"),
        workspace("w04"),
        workspace("w05"),
    )
    lines = render.sidebar_lines(data_, "w03", width=40, height=5)
    assert len(lines) == 5
    text = render.plain_text(lines)
    assert "w03" in text
    assert "▲▼ more" in text or "▲ more" in text or "▼ more" in text

    full = render.render_screen(
        data_,
        project="/tmp/project",
        selected_slug="w03",
        width=80,
        height=12,
    )
    assert len(full) == 12
    assert all(render.display_width("".join(span.text for span in line)) == 80 for line in full)


def test_sidebar_narrow_width_collapses_rows_progressively() -> None:
    ws = workspace("alpha", "in-progress", requirement="REQ-001")
    two_line = render.sidebar_lines(data(ws), "alpha", width=24)
    assert "REQ-001" in render.plain_text(two_line)
    assert len(text_lines(two_line)) == 3 + 1 + 2  # header + group + row lines

    one_line = render.sidebar_lines(data(ws), "alpha", width=20)
    one_text = render.plain_text(one_line)
    assert "alpha" in one_text
    assert "● " in one_text
    assert "REQ-001" not in one_text
    assert "in-progress" not in one_text

    dot_only = render.sidebar_lines(data(ws), "alpha", width=9)
    dot_text = render.plain_text(dot_only)
    assert "alpha" not in dot_text
    assert any(span.text == "▌" or span.text == "▌ " for line in dot_only for span in line)
    assert any(span.text == "● " for line in dot_only for span in line)


def test_sidebar_missing_fields_and_control_characters() -> None:
    ws = workspace(
        "a\x1bb",
        "in-progress",
        requirement="REQ-\x071",
        attention={"kind": "approval", "message": "x"},
        stages=[],
        features=[],
        tickets=[],
    )
    lines = render.sidebar_lines(data(ws), "a\x1bb", width=40)
    text = render.plain_text(lines)
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "a b" in text
    assert "REQ- 1" in text
    assert "0/5" in text
    assert "0F · 0T" in text
