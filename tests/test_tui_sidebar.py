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


def test_sidebar_header_shows_workspace_count() -> None:
    data_ = data(
        workspace("att-verify", "in-progress", attention={"kind": "verification", "message": "x"}),
        workspace("att-approve", "in-progress", attention={"kind": "approval", "message": "y"}),
        workspace("work", "in-progress"),
        workspace("finished", "done"),
        workspace("broken", "invalid-done"),
    )
    lines = render.sidebar_lines(data_, "work", width=40)
    rendered = texts(lines)
    assert rendered[0].strip() == "WORKSPACES"
    assert rendered[1].strip() == "5 workspaces"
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
            "INVALID",
            "NEEDS ATTENTION",
            "AWAITING APPROVAL",
            "IN PROGRESS",
            "DONE",
        )
    }
    assert list(positions.values()) == sorted(positions.values())
    assert positions["INVALID"] < rendered.index("invalid1") < positions["NEEDS ATTENTION"]
    assert rendered.index("needs1") < rendered.index("needs2") < positions["AWAITING APPROVAL"]
    assert positions["AWAITING APPROVAL"] < rendered.index("approve1") < positions["IN PROGRESS"]
    assert rendered.index("prog1") < positions["DONE"]
    assert rendered.index("done1") < rendered.index("done2")


def test_sidebar_hides_empty_groups_and_handles_zero_workspaces() -> None:
    only_done = render.plain_text(render.sidebar_lines(data(workspace("done1")), "done1", width=40))
    assert "DONE" in only_done
    for hidden in ("INVALID", "NEEDS ATTENTION", "AWAITING APPROVAL", "IN PROGRESS"):
        assert hidden not in only_done

    empty = render.plain_text(render.sidebar_lines(data(), None, width=40))
    assert "WORKSPACES" in empty
    assert "0 workspaces" in empty
    assert "(none)" in empty


def test_sidebar_rows_show_two_line_slug_activity_and_percent() -> None:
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
    slug_index = next(
        index for index, line in enumerate(lines) if "alpha" in render.plain_text([line])
    )
    first = render.plain_text([lines[slug_index]])
    second = render.plain_text([lines[slug_index + 1]])
    assert first.startswith("▌ ● alpha")
    assert render.display_width(first) == 40
    assert second.startswith("▌   Active")
    assert second.rstrip().endswith("40%")
    assert render.display_width(second) == 40
    assert all(span.style == "selected" for span in lines[slug_index])
    assert all(span.style == "selected" for span in lines[slug_index + 1])


def test_sidebar_activity_labels_follow_workspace_state() -> None:
    blocked = workspace(
        "blocked",
        "in-progress",
        implementation={"status": "blocked", "verified": 0, "total": 2},
        tickets=[
            {
                "id": "T001",
                "title": "Blocked",
                "feature": "F001",
                "status": "pending",
                "blocked_by": [],
                "acceptance": {"checked": 0, "total": 1},
                "implementation": "blocked",
            }
        ],
    )
    stale = workspace(
        "stale",
        "in-progress",
        tickets=[
            {
                "id": "T001",
                "title": "Stale",
                "feature": "F001",
                "status": "pending",
                "blocked_by": [],
                "acceptance": {"checked": 0, "total": 1},
                "implementation": "in-progress",
                "implementation_updated_at": "2026-12-17T09:00:00Z",
            }
        ],
        updated_at="2026-12-17T09:00:00Z",
    )
    awaiting = workspace(
        "awaiting",
        "in-progress",
        attention={"kind": "approval", "stage": "requirement", "message": "ready"},
    )
    active = workspace("active", "in-progress")
    done = workspace("done", "done")
    rendered = render.plain_text(
        render.sidebar_lines(
            data(blocked, stale, awaiting, active, done),
            None,
            width=40,
            now="2026-12-17T10:00:00Z",
        )
    )
    assert "Blocked" in rendered
    assert "Stale" in rendered
    assert "Awaiting" in rendered
    assert "Active" in rendered
    assert "Done" in rendered


def test_selected_row_uses_selection_bar_and_style() -> None:
    data_ = data(workspace("alpha"), workspace("beta", "in-progress"))
    lines = render.sidebar_lines(data_, "beta", width=40)
    selected_lines = [
        line for line in lines if any(span.style == "selected" for span in line)
    ]
    assert len(selected_lines) == 2
    assert all(
        span.style == "selected"
        for line in selected_lines
        for span in line
    )
    assert all("▌" in render.plain_text([line]) for line in selected_lines)
    assert not any("▌" in span.text for line in lines for span in line if line not in selected_lines)
    alpha_lines = [
        line for line in lines if "alpha" in render.plain_text([line])
    ]
    assert len(alpha_lines) == 1
    assert all(
        span.style in {"plain", "bold", "muted", "green"} for span in alpha_lines[0]
    )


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
    assert all(render.display_width("".join(s.text for s in line)) <= 12 for line in narrow)

    tiny = render.sidebar_lines(data(ws), "alpha", width=5)
    assert all(render.display_width("".join(s.text for s in line)) <= 5 for line in tiny)

    weird = workspace("a\x1bb", "in-progress", requirement="REQ-\x071")
    text = render.plain_text(render.sidebar_lines(data(weird), weird["slug"], width=40))
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "a b" in text
