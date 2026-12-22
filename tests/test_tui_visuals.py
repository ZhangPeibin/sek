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


def test_sparkline_and_stacked_bar_shapes() -> None:
    spark = render.sparkline_spans([0, 50, 100], width=10)
    assert "".join(span.text for span in spark) == "▁▅█"
    assert len({span.style for span in spark}) >= 2
    assert render.sparkline_spans([], 10) == []
    bar = render.stacked_bar_spans([(2, "green"), (1, "blue")], 9)
    assert "".join(span.text for span in bar) == "█████████"
    assert bar[0].style == "green"
    assert bar[1].style == "blue"
    empty = render.stacked_bar_spans([(0, "green")], 5)
    assert "".join(span.text for span in empty) == "░░░░░"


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


def test_section_rule_and_pill_styles() -> None:
    rule = render.section_rule("Features", 20)
    text = render.plain_text([rule])
    assert text.startswith("Features ─")
    assert render.display_width(text) == 20
    assert render.status_pill_style("done") == "pill_green"
    assert render.status_pill_style("verifying") == "pill_blue"
    assert render.status_pill_style("needs-attention") == "pill_red"
    assert render.status_pill_style("unknown") == "pill_gray"
    assert render.plain_text([render.pill_spans("done", "done")]) == " done "


def test_overview_hero_panels_and_rail() -> None:
    from test_tui_views import payload, workspace

    data = payload(workspace())
    lines = render.overview_lines(data, "alpha", width=120)
    text = render.plain_text(lines)
    assert "╭─ Overall progress" in text
    assert "╭─ Workspace status" in text
    assert "per workspace" in text
    assert "workspace" in text and "spark" not in text
    assert "Stages" in text
    assert "▁" in text or "█" in text
    narrow = render.plain_text(render.overview_lines(data, "alpha", width=60))
    assert "╭─ Overall progress" not in narrow


def _bar_cells(text: str) -> int:
    return text.count("█") + text.count("░")


def test_overview_compact_hero_bars_share_adaptive_width() -> None:
    from test_tui_views import payload, workspace

    data = payload(workspace())
    previous = 0
    for width in (12, 30, 60, 95):
        lines = render.overview_lines(data, "alpha", width=width)
        first = render.plain_text([lines[0]])
        second = render.plain_text([lines[1]])
        first_bar = _bar_cells(first)
        second_bar = _bar_cells(second)
        assert first_bar == second_bar
        assert first_bar <= render.MAX_HERO_BAR_WIDTH
        assert render.display_width(first) <= width
        assert render.display_width(second) <= width
        assert first_bar >= previous
        previous = first_bar
    assert previous == render.MAX_HERO_BAR_WIDTH


def test_overview_compact_hero_handles_tiny_widths() -> None:
    from test_tui_views import payload, workspace

    data = payload(workspace())
    for width in range(1, 6):
        lines = render.overview_lines(data, "alpha", width=width)
        for line in lines[:2]:
            assert render.display_width(render.plain_text([line])) <= width


def test_overview_wide_hero_panels_share_bar_width() -> None:
    from test_tui_views import payload, workspace

    data = payload(workspace())
    for width in (96, 120, 160):
        lines = render.overview_lines(data, "alpha", width=width)
        segments = render.plain_text([lines[1]]).split("│")
        assert len(segments) >= 5
        left_bar = _bar_cells(segments[1])
        right_bar = _bar_cells(segments[3])
        assert left_bar == right_bar
        assert 0 < left_bar <= render.MAX_HERO_BAR_WIDTH
