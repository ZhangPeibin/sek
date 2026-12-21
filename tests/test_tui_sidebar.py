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


def texts(lines: list[list[render.Span]]) -> list[str]:
    return render.plain_text(lines).splitlines()


def test_sidebar_header_shows_workspaces_and_summary_counts() -> None:
    data_ = data(
        workspace("att-verify", "in-progress", attention={"kind": "verification", "message": "x"}),
        workspace("att-approve", "in-progress", attention={"kind": "approval", "message": "y"}),
        workspace("work", "in-progress"),
        workspace("finished", "done"),
        workspace("broken", "invalid-done"),
    )
    lines = render.sidebar_lines(data_, "work", width=40)
    rendered = texts(lines)
    assert rendered[0].strip() == "Workspaces  5"
    assert "2 attention" in rendered[1]
    assert "3 active" in rendered[1]
    assert rendered[2].strip() == ""


def test_sidebar_groups_by_priority_and_preserves_order() -> None:
    data_ = data(
        workspace("done1", "done"),
        workspace("needs1", "in-progress", attention={"kind": "verification"}),
        workspace("invalid1", "invalid"),
        workspace("approve1", "in-progress", attention={"kind": "approval"}),
        workspace("prog1", "in-progress"),
        workspace("done2", "done"),
        workspace("needs2", "in-progress", attention={"kind": "stale"}),
    )
    rendered = render.plain_text(render.sidebar_lines(data_, "prog1", width=40))
    positions = {
        label: rendered.index(label)
        for label in (
            "Invalid",
            "Needs attention",
            "Awaiting approval",
            "In progress",
            "Done",
        )
    }
    assert list(positions.values()) == sorted(positions.values())
    assert positions["Invalid"] < rendered.index("invalid1") < positions["Needs attention"]
    assert rendered.index("needs1") < rendered.index("needs2") < positions["Awaiting approval"]
    assert positions["Awaiting approval"] < rendered.index("approve1") < positions["In progress"]
    assert rendered.index("prog1") < positions["Done"]
    assert rendered.index("done1") < rendered.index("done2")


def test_sidebar_hides_empty_groups_and_handles_zero_workspaces() -> None:
    only_done = render.plain_text(render.sidebar_lines(data(workspace("done1")), "done1", width=40))
    assert "Done" in only_done
    for hidden in ("Invalid", "Needs attention", "Awaiting approval", "In progress"):
        assert hidden not in only_done

    empty = render.plain_text(render.sidebar_lines(data(), None, width=40))
    assert "Workspaces  0" in empty
    assert "0 attention" in empty
    assert "0 active" in empty
    assert "(none)" in empty


def test_sidebar_rows_show_slug_and_stage_progress() -> None:
    ws = workspace(
        "alpha",
        "in-progress",
        stages=[
            {"id": "requirement", "status": "approved"},
            {"id": "code-plan", "status": "verified"},
            {"id": "specs", "status": "pending"},
            {"id": "tickets", "status": "pending"},
            {"id": "final-check", "status": "pending"},
        ],
    )
    lines = render.sidebar_lines(data(ws), "alpha", width=40)
    row = next(line for line in lines if any("alpha" in span.text for span in line))
    joined = "".join(span.text for span in row)
    assert joined.startswith("● alpha")
    assert joined.endswith("2/5")
    assert render.display_width(joined) == 40
    assert all(span.style == "selected" for span in row)


def test_selected_row_uses_reverse_style_only() -> None:
    data_ = data(workspace("alpha"), workspace("beta", "in-progress"))
    lines = render.sidebar_lines(data_, "beta", width=40)
    alpha_line = next(line for line in lines if "alpha" in "".join(s.text for s in line))
    beta_lines = [line for line in lines if any(span.style == "selected" for span in line)]
    assert len(beta_lines) == 1
    assert all(span.style == "selected" for span in beta_lines[0])
    assert all(span.style in {"plain", "bold", "muted", "green"} for span in alpha_line)
    assert not any("▌" in span.text for line in lines for span in line)


def test_sidebar_scrolls_to_keep_selection_visible_with_overflow_markers() -> None:
    workspaces = [workspace(f"w{index:02d}") for index in range(1, 11)]
    data_ = data(*workspaces)

    middle = render.plain_text(render.sidebar_lines(data_, "w05", width=40, height=10))
    assert len(render.sidebar_lines(data_, "w05", width=40, height=10)) == 10
    assert "w05" in middle
    assert "▲ more" in middle
    assert "▼ more" in middle

    top = render.plain_text(render.sidebar_lines(data_, "w01", width=40, height=10))
    assert "w01" in top
    assert "▲ more" not in top
    assert "▼ more" in top

    bottom = render.plain_text(render.sidebar_lines(data_, "w10", width=40, height=10))
    assert "w10" in bottom
    assert "▲ more" in bottom
    assert "▼ more" not in bottom
    assert "▲ more" not in render.plain_text(render.sidebar_lines(data_, "w10", width=40, height=100))


def test_sidebar_small_height_never_exceeds_capacity() -> None:
    data_ = data(*(workspace(f"w{index:02d}") for index in range(1, 6)))
    lines = render.sidebar_lines(data_, "w03", width=40, height=5)
    assert len(lines) == 5
    rendered = render.plain_text(lines)
    assert "w03" in rendered
    full = render.render_screen(
        data_, project="/tmp/project", selected_slug="w03", width=80, height=12
    )
    assert len(full) == 12
    assert all(render.display_width("".join(span.text for span in line)) == 80 for line in full)


def test_sidebar_narrow_width_and_missing_fields_are_safe() -> None:
    ws = workspace("alpha", "in-progress", stages=[])
    narrow = render.sidebar_lines(data(ws), "alpha", width=12)
    rendered = render.plain_text(narrow)
    assert "alpha" in rendered
    assert "0/5" in rendered
    assert all(render.display_width("".join(s.text for s in line)) <= 12 for line in narrow)

    tiny = render.sidebar_lines(data(ws), "alpha", width=5)
    assert all(render.display_width("".join(s.text for s in line)) <= 5 for line in tiny)

    weird = workspace("a\x1bb", "in-progress", requirement="REQ-\x071")
    text = render.plain_text(render.sidebar_lines(data(weird), weird["slug"], width=40))
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "a b" in text
