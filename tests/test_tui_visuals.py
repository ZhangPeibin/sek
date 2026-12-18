from __future__ import annotations

from sek.tui import render


def test_gradient_progress_uses_multiple_gradient_tokens() -> None:
    spans = render.progress_spans(100, 10)
    tokens = [span.style for span in spans if span.text.startswith("█")]
    assert len(set(tokens)) >= 3
    assert all(token.startswith("grad") for token in tokens)
    assert "".join(span.text for span in spans) == "██████████"
    partial = render.progress_spans(50, 10)
    assert "".join(span.text for span in partial) == "█████░░░░░"
    plain = render.progress_spans(50, 4, filled_style="green")
    assert plain[0].style == "green"
    zero = render.progress_spans(0, 6)
    assert "".join(span.text for span in zero) == "░░░░░░"


def test_sparkline_shape_and_styles() -> None:
    spark = render.sparkline_spans([0, 50, 100], width=10)
    assert "".join(span.text for span in spark) == "▁▅█"
    assert len({span.style for span in spark}) >= 2
    assert render.sparkline_spans([], 10) == []


def test_panel_lines_frame_and_clip() -> None:
    body = [[render.Span("hello")], [render.Span("world")]]
    lines = render.panel_lines("Title", body, 20)
    assert len(lines) == 4
    text = render.plain_text(lines)
    assert text.splitlines()[0].startswith("╭─ Title ")
    assert text.splitlines()[-1].startswith("╰")
    for line in lines:
        assert render.display_width("".join(span.text for span in line)) == 20
    narrow = render.panel_lines("Title", body, 6)
    assert [render.plain_text([line]) for line in narrow] == ["hello ", "world "]


def test_status_badges_only_tint_active_states() -> None:
    assert render.status_pill_style("in-progress") == "pill_blue"
    assert render.status_pill_style("awaiting-approval") == "pill_yellow"
    assert render.status_pill_style("needs-attention") == "pill_red"
    done = render.status_badge_spans("done", "done")
    assert rendered_style(done) == "green"
    pending = render.status_badge_spans("pending", "pending")
    assert rendered_style(pending) == "gray"
    active = render.status_badge_spans("in-progress", "in-progress")
    assert active[0].style == "pill_blue"
    awaiting = render.status_badge_spans("awaiting-approval", "awaiting-approval")
    assert awaiting[0].style == "pill_yellow"
    heading = render.heading_spans("Workspaces", "3")
    assert render.plain_text([heading]) == "Workspaces  3"


def rendered_style(spans: list[render.Span]) -> str:
    return spans[0].style


def test_overview_panel_replaces_duplicated_hero_panels() -> None:
    from test_tui_views import payload, workspace

    data = payload(workspace())
    lines = render.overview_lines(data, "alpha", width=120)
    text = render.plain_text(lines)
    assert "╭─ Overall progress" in text
    assert "╭─ Workspace status" not in text
    assert "per workspace" in text
    assert "Workspace / Title" in text
    assert "Progress / Tickets" in text
    assert "Stages" not in text
    assert "F001" not in text
    narrow = render.plain_text(render.overview_lines(data, "alpha", width=70))
    assert "╭─ Overall progress" in narrow
    assert "Workspaces" in narrow
