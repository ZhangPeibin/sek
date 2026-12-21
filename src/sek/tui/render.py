"""Pure terminal rendering for the planning tracker TUI.

Everything here returns plain styled spans, so screen content, layout, colours,
scrolling, graph layout, and escaping can be tested without a real terminal.
Styles are semantic token names mapped to terminal colours by ``theme.py``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import metrics, theme
from .graph import GraphLayout, build_graph


@dataclass(frozen=True)
class Span:
    text: str
    style: str = "plain"


STATUS_STYLES = {
    "done": "green",
    "approved": "green",
    "verified": "green",
    "completed": "green",
    "in-progress": "blue",
    "awaiting-approval": "yellow",
    "awaiting-confirmation": "yellow",
    "needs-attention": "red",
    "invalid": "red",
    "invalid-done": "red",
    "failed": "red",
    "blocked": "yellow",
    "pending": "gray",
    "unknown": "yellow",
    "empty": "gray",
}

PILL_STYLES = {
    "done": "pill_green",
    "approved": "pill_green",
    "verified": "pill_green",
    "completed": "pill_green",
    "in-progress": "pill_blue",
    "awaiting-approval": "pill_yellow",
    "awaiting-confirmation": "pill_yellow",
    "needs-attention": "pill_red",
    "invalid": "pill_red",
    "invalid-done": "pill_red",
    "failed": "pill_red",
    "blocked": "pill_yellow",
    "pending": "pill_gray",
    "unknown": "pill_gray",
    "empty": "pill_gray",
}

GRADIENT_TOKENS = ("grad1", "grad2", "grad3", "grad4", "grad5")
SPARK_GLYPHS = "▁▂▃▄▅▆▇█"


def status_style(status: object) -> str:
    return STATUS_STYLES.get(str(status), "gray")


def status_pill_style(status: object) -> str:
    return PILL_STYLES.get(str(status), "pill_gray")


def implementation_style(status: object) -> str:
    return {
        "pending": "gray",
        "in-progress": "blue",
        "verified": "green",
        "completed": "green",
        "awaiting-confirmation": "yellow",
        "failed": "red",
        "blocked": "yellow",
        "unknown": "yellow",
    }.get(str(status), "gray")


def _project_implementation_summary(data: dict) -> dict | None:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return None
    entries = [
        item["implementation"]
        for item in workspaces
        if isinstance(item, dict) and isinstance(item.get("implementation"), dict)
    ]
    if not entries:
        return None
    statuses = [str(entry.get("status") or "unknown") for entry in entries]
    has_problem = any(entry.get("problems") for entry in entries)
    verified = sum(
        entry.get("verified", 0)
        for entry in entries
        if isinstance(entry.get("verified"), int)
    )
    total = sum(
        entry.get("total", 0)
        for entry in entries
        if isinstance(entry.get("total"), int)
    )
    if has_problem or any(status == "unknown" for status in statuses):
        status = "unknown"
    elif any(status == "failed" for status in statuses):
        status = "failed"
    elif any(status == "blocked" for status in statuses):
        status = "blocked"
    elif all(status == "completed" for status in statuses):
        status = "completed"
    elif any(status in ("in-progress", "completed") for status in statuses) or verified:
        status = "in-progress"
    else:
        status = "pending"
    return {"status": status, "verified": verified, "total": total, "problems": has_problem}


def pill_spans(label: object, status: object) -> list[Span]:
    return [Span(f" {sanitize(label)} ", status_pill_style(status))]


def section_rule(title: str, width: int, style: str = "accent") -> list[Span]:
    width = max(0, int(width))
    safe = sanitize(title)
    title_width = display_width(safe)
    if width <= title_width + 2:
        return [Span(safe, style)]
    remaining = width - title_width - 1
    return [Span(safe, style), Span(" " + "─" * remaining, "divider")]


def sanitize(value: object) -> str:
    text = "" if value is None else str(value)
    out: list[str] = []
    for char in text:
        code = ord(char)
        if code < 32 or code == 127 or 0x80 <= code <= 0x9F:
            out.append(" ")
        else:
            out.append(char)
    return "".join(out)


def char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def display_width(text: str) -> int:
    return sum(char_width(char) for char in text)


def clip_text(text: str, width: int) -> str:
    if width <= 0:
        return ""
    safe = sanitize(text)
    out: list[str] = []
    used = 0
    for char in safe:
        cell = char_width(char)
        if used + cell > width:
            break
        out.append(char)
        used += cell
    return "".join(out) + " " * (width - used)


def clip_spans(spans: list[Span], width: int) -> list[Span]:
    if width <= 0:
        return []
    result: list[Span] = []
    used = 0
    stop = False
    for span in spans:
        safe = sanitize(span.text)
        if not safe:
            continue
        part: list[str] = []
        for char in safe:
            cell = char_width(char)
            if used + cell > width:
                stop = True
                break
            part.append(char)
            used += cell
        if part:
            result.append(Span("".join(part), span.style))
        if stop or used >= width:
            break
    if used < width:
        result.append(Span(" " * (width - used), "plain"))
    return result


def plain_text(lines: list[list[Span]]) -> str:
    return "\n".join("".join(span.text for span in line) for line in lines)


def _field(text: object, width: int, style: str = "plain") -> Span:
    return Span(clip_text("" if text is None else str(text), max(0, width)), style)


def _split_cells(text: str, width: int) -> tuple[str, str]:
    head: list[str] = []
    used = 0
    for index, char in enumerate(text):
        cell = char_width(char)
        if used + cell > width:
            return "".join(head), text[index:]
        head.append(char)
        used += cell
    return text, ""


def wrap_display(text: object, width: int, max_lines: int = 2) -> list[str]:
    """Wrap sanitized text on word boundaries, truncating after max_lines."""
    width = max(1, int(width))
    max_lines = max(1, int(max_lines))
    words = sanitize("" if text is None else str(text)).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    index = 0
    truncated = False
    while index < len(words):
        word = words[index]
        candidate = word if not current else current + " " + word
        if display_width(candidate) <= width:
            current = candidate
            index += 1
            continue
        if current:
            lines.append(current)
            current = ""
            if len(lines) >= max_lines:
                truncated = True
                break
            continue
        head, tail = _split_cells(word, width)
        if not head:
            head, tail = word[:1], word[1:]
        lines.append(head)
        if len(lines) >= max_lines:
            truncated = bool(tail) or index + 1 < len(words)
            break
        if tail:
            words[index] = tail
        else:
            index += 1
    else:
        if current:
            lines.append(current)
    if truncated and lines:
        tail = lines[-1]
        while tail and display_width(tail) + 1 > width:
            tail = tail[:-1]
        lines[-1] = tail + "…"
    return lines[:max_lines] or [""]


def truncate_text(text: object, width: int) -> str:
    safe = sanitize("" if text is None else str(text))
    width = max(0, int(width))
    if display_width(safe) <= width:
        return safe
    if width <= 1:
        return _split_cells(safe, width)[0]
    head, _ = _split_cells(safe, width - 1)
    return head + "…"


def progress_spans(
    percent: int | None,
    width: int,
    *,
    filled_style: str | None = None,
) -> list[Span]:
    width = max(1, int(width))
    percent = max(0, min(100, int(percent or 0)))
    filled = round(percent * width / 100)
    if percent > 0 and filled == 0:
        filled = 1
    if percent < 100 and filled == width and percent > 0:
        filled = width - 1
    spans: list[Span] = []
    if filled:
        if filled_style is not None:
            spans.append(Span("█" * filled, filled_style))
        else:
            run_style = None
            run_chars = 0
            for index in range(filled):
                token = GRADIENT_TOKENS[min(4, index * 5 // width)]
                if token == run_style:
                    run_chars += 1
                    continue
                if run_style is not None:
                    spans.append(Span("█" * run_chars, run_style))
                run_style = token
                run_chars = 1
            if run_style is not None:
                spans.append(Span("█" * run_chars, run_style))
    if filled < width:
        spans.append(Span("░" * (width - filled), "border"))
    return spans


def sparkline_spans(values: list[int], width: int | None = None) -> list[Span]:
    numbers = [max(0, min(100, int(value))) for value in values]
    if width is not None:
        numbers = numbers[: max(1, int(width))]
    if not numbers:
        return []
    spans: list[Span] = []
    total = len(numbers)
    for index, value in enumerate(numbers):
        level = min(len(SPARK_GLYPHS) - 1, round(value / 100 * (len(SPARK_GLYPHS) - 1)))
        token = GRADIENT_TOKENS[min(4, index * 5 // total)]
        spans.append(Span(SPARK_GLYPHS[level], token))
    return spans


def stacked_bar_spans(
    segments: list[tuple[int, str]],
    width: int,
) -> list[Span]:
    width = max(1, int(width))
    positive = [(value, style) for value, style in segments if value > 0]
    total = sum(value for value, _ in positive)
    if total <= 0:
        return [Span("░" * width, "border")]
    exact = [(value * width / total, style) for value, style in positive]
    counts = [int(value) for value, _ in exact]
    remainder = width - sum(counts)
    order = sorted(
        range(len(exact)),
        key=lambda index: exact[index][0] - counts[index],
        reverse=True,
    )
    for index in order[:remainder]:
        counts[index] += 1
    spans = [
        Span("█" * count, style)
        for count, (_, style) in zip(counts, positive)
        if count > 0
    ]
    return spans


def panel_lines(
    title: object,
    body: list[list[Span]],
    width: int,
    *,
    border_style: str = "border",
    title_style: str = "accent",
) -> list[list[Span]]:
    width = max(1, int(width))
    if width < 8:
        return [clip_spans(line, width) for line in body or [[]]]
    title_spans = (
        list(title) if isinstance(title, list) else [Span(sanitize(title), title_style)]
    )
    inner = width - 4
    title_clipped = clip_spans(title_spans, max(0, width - 5))
    while title_clipped and not title_clipped[-1].text.strip() and title_clipped[-1].text:
        # Trim trailing padding so the top border stays flush.
        trimmed = title_clipped[-1].text.rstrip()
        if trimmed:
            title_clipped[-1] = Span(trimmed, title_clipped[-1].style)
            break
        title_clipped.pop()
    title_width = sum(display_width(span.text) for span in title_clipped)
    remaining = max(0, width - 5 - title_width)
    top = (
        [Span("╭─ ", border_style)]
        + title_clipped
        + [Span(" " + "─" * remaining + "╮", border_style)]
    )
    lines: list[list[Span]] = [clip_spans(top, width)]
    for row in body or [[Span("")]]:
        lines.append(
            [Span("│ ", border_style)]
            + clip_spans(row, inner)
            + [Span(" │", border_style)]
        )
    lines.append(clip_spans([Span("╰" + "─" * (width - 2) + "╯", border_style)], width))
    return lines


STAGE_GLYPHS = {
    "approved": ("✓", "green"),
    "verified": ("✓", "green"),
    "done": ("✓", "green"),
    "completed": ("✓", "green"),
    "awaiting-approval": ("◐", "yellow"),
    "in-progress": ("◐", "blue"),
    "needs-attention": ("!", "red"),
    "invalid": ("!", "red"),
    "invalid-done": ("!", "red"),
    "pending": ("○", "gray"),
    "empty": ("○", "gray"),
}


def stage_glyph(status: object) -> tuple[str, str]:
    return STAGE_GLYPHS.get(str(status), ("○", "gray"))


def stage_rail_spans(stages: list[dict]) -> list[Span]:
    spans: list[Span] = []
    for index, stage in enumerate(stages):
        status = str(stage.get("status") or "pending")
        glyph, style = stage_glyph(status)
        spans.append(Span(glyph, style))
        if index < len(stages) - 1:
            done = status in ("approved", "verified", "done", "completed")
            spans.append(Span("━━" if done else "──", "green" if done else "divider"))
    return spans


def _selected(spans: list[Span], selected: bool, width: int) -> list[Span]:
    clipped = clip_spans(spans, width)
    if not selected:
        return clipped
    return [Span(span.text, "selected") for span in clipped]


def main_height(height: int, width: int = 100) -> int:
    height = max(0, int(height))
    return max(0, height - 2)


def panel_widths(width: int) -> tuple[int, int]:
    width = max(1, int(width))
    if width < 96:
        return (0, width)
    left_width = min(28, max(22, width * 22 // 100))
    right_width = max(1, width - left_width - 7)
    return (left_width, right_width)


def _summary(data: dict) -> dict:
    summary = data.get("summary") if isinstance(data, dict) else None
    if not isinstance(summary, dict):
        summary = {}
    by_status = summary.get("by_status") if isinstance(summary.get("by_status"), dict) else {}
    return {
        "workspaces": summary.get("workspaces", 0) if isinstance(summary.get("workspaces"), int) else 0,
        "by_status": by_status,
        "attention": summary.get("attention", 0) if isinstance(summary.get("attention"), int) else 0,
        "features": summary.get("features", 0) if isinstance(summary.get("features"), int) else 0,
        "tickets": summary.get("tickets", 0) if isinstance(summary.get("tickets"), int) else 0,
        "published_issues": summary.get("published_issues", 0)
        if isinstance(summary.get("published_issues"), int)
        else 0,
    }


def project_status(data: dict) -> str:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list) or not workspaces:
        return "empty"
    statuses = [str(item.get("status", "")) for item in workspaces if isinstance(item, dict)]
    attentions = [
        item.get("attention")
        for item in workspaces
        if isinstance(item, dict) and item.get("attention")
    ]
    if any(status in ("invalid", "invalid-done") for status in statuses):
        return "invalid"
    if any((attention or {}).get("kind") != "approval" for attention in attentions):
        return "needs-attention"
    if attentions:
        return "awaiting-approval"
    if statuses and all(status == "done" for status in statuses):
        return "done"
    return "in-progress"


def last_updated(data: dict) -> str:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return "n/a"
    stamps = [
        str(item.get("updated_at"))
        for item in workspaces
        if isinstance(item, dict) and item.get("updated_at")
    ]
    return max(stamps) if stamps else "n/a"


def _workspace(data: dict, slug: str | None) -> dict | None:
    if slug is None or not isinstance(data, dict):
        return None
    workspaces = data.get("workspaces")
    if not isinstance(workspaces, list):
        return None
    for item in workspaces:
        if isinstance(item, dict) and item.get("slug") == slug:
            return item
    return None


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _error_lines(error: str) -> list[list[Span]]:
    return [
        [Span("Status error", "error")],
        [Span(sanitize(error), "error")],
        [Span("Press r to retry or q to quit.", "muted")],
        [],
    ]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

SIDEBAR_GROUPS = (
    "Invalid",
    "Needs attention",
    "Awaiting approval",
    "In progress",
    "Done",
)


def _sidebar_group(workspace: dict) -> str:
    status = str(workspace.get("status") or "")
    attention = workspace.get("attention")
    if status in ("invalid", "invalid-done"):
        return "Invalid"
    if isinstance(attention, dict):
        return "Awaiting approval" if attention.get("kind") == "approval" else "Needs attention"
    if status == "in-progress":
        return "In progress"
    if status == "done":
        return "Done"
    return "In progress"


def _stage_progress(workspace: dict) -> str:
    stages = workspace.get("stages") if isinstance(workspace.get("stages"), list) else []
    completed = sum(
        1
        for stage in stages
        if isinstance(stage, dict) and stage.get("status") in ("approved", "verified")
    )
    total = len(stages) if stages else 5
    return f"{completed}/{total}"


def _sidebar_row(workspace: dict, selected: bool, width: int) -> list[Span]:
    slug = sanitize(workspace.get("slug") or "")
    if width < 10:
        return _selected([Span(slug, "plain")], selected, width)
    progress = _stage_progress(workspace)
    slug_width = max(1, width - display_width(progress) - 1)
    slug_text = clip_text(slug, slug_width).rstrip()
    pad = max(0, slug_width - display_width(slug_text))
    spans: list[Span] = [Span(slug_text, "bold")]
    if pad:
        spans.append(Span(" " * pad, "plain"))
    spans.append(Span(" " + progress, "muted"))
    return _selected(spans, selected, width)


def sidebar_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    width: int = 28,
    height: int | None = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    data = data if isinstance(data, dict) else {}
    raw_workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    workspaces = [item for item in raw_workspaces if isinstance(item, dict)]
    attention_count = sum(1 for item in workspaces if item.get("attention"))
    active_count = sum(1 for item in workspaces if item.get("status") == "in-progress")
    header = [
        clip_spans([Span("Workspaces", "title"), Span(f"  {len(workspaces)}", "muted")], width),
        clip_spans(
            [
                Span(str(attention_count), "red" if attention_count else "gray"),
                Span(" attention", "muted"),
                Span(" · ", "divider"),
                Span(str(active_count), "blue" if active_count else "gray"),
                Span(" active", "muted"),
            ],
            width,
        ),
        clip_spans([], width),
    ]

    grouped: dict[str, list[dict]] = {name: [] for name in SIDEBAR_GROUPS}
    for workspace in workspaces:
        grouped[_sidebar_group(workspace)].append(workspace)

    list_lines: list[list[Span]] = []
    selected_indices: list[int] = []
    if not workspaces:
        list_lines.append(clip_spans([Span("  (none)", "muted")], width))
    for label in SIDEBAR_GROUPS:
        items = grouped[label]
        if not items:
            continue
        list_lines.append(
            clip_spans([Span(f"{label}  {len(items)}", "muted")], width)
        )
        for workspace in items:
            raw_slug = workspace.get("slug")
            selected = isinstance(raw_slug, str) and raw_slug == selected_slug
            row = _sidebar_row(workspace, selected, width)
            start = len(list_lines)
            list_lines.append(row)
            if selected:
                selected_indices.append(start)

    if height is None:
        return header + list_lines

    capacity = max(0, int(height))
    if capacity <= len(header):
        return header[:capacity]
    available = capacity - len(header)
    if available >= len(list_lines):
        return header + list_lines
    if available == 1:
        if selected_indices and list_lines:
            return header + [list_lines[min(selected_indices[0], len(list_lines) - 1)]]
        return header + list_lines[:1]

    content_cap = max(1, available - 2)
    total = len(list_lines)
    start_row = 0
    if selected_indices:
        selected_start = min(selected_indices)
        selected_end = max(selected_indices)
        block_len = min(selected_end - selected_start + 1, content_cap)
        ideal = selected_start - max(0, (content_cap - block_len) // 2)
        start_row = max(0, min(ideal, max(0, total - content_cap)))
        if selected_end >= start_row + content_cap:
            start_row = max(0, selected_end - content_cap + 1)
        if selected_start < start_row:
            start_row = max(0, selected_start)
    window = list_lines[start_row : start_row + content_cap]
    visible: list[list[Span]] = []
    if start_row > 0:
        visible.append(clip_spans([Span("▲ more", "muted")], width))
    visible.extend(window)
    if start_row + len(window) < total:
        visible.append(clip_spans([Span("▼ more", "muted")], width))
    if len(visible) > available:
        top_hidden = start_row > 0
        bottom_hidden = start_row + len(window) < total
        if top_hidden and bottom_hidden and available >= 2:
            window = window[: available - 1]
            visible = [clip_spans([Span("▲▼ more", "muted")], width)] + window
        else:
            visible = visible[:available]
    return header + visible


# ---------------------------------------------------------------------------
# Top chrome: header, KPI strip, footer
# ---------------------------------------------------------------------------


def header_line(data: dict, project: Path | str, width: int | None = None) -> list[Span]:
    overall = project_status(data)
    left: list[Span] = [
        Span(" "),
        Span("◆ ", "grad2"),
        Span("s", "grad1"),
        Span("e", "grad2"),
        Span("k", "grad3"),
        Span("   "),
        Span("project ", "muted"),
        Span(sanitize(project), "bold"),
        Span("   "),
        *pill_spans(overall, overall),
    ]
    right: list[Span] = [
        Span(f"updated {sanitize(last_updated(data))}", "muted"),
    ]
    if width is None:
        return left + [Span("   ")] + right
    left_width = sum(display_width(span.text) for span in left)
    right_width = sum(display_width(span.text) for span in right)
    gap = int(width) - left_width - right_width
    if gap >= 1:
        return left + [Span(" " * gap)] + right
    return left


AREA_TITLES = {
    "workspaces": "Workspaces",
    "board": "Board",
    "timeline": "Timeline",
    "flow": "Flow",
}
AREA_TOKENS = {
    "workspaces": "area_workspaces",
    "board": "area_board",
    "timeline": "area_timeline",
    "flow": "area_flow",
}


def area_header(area: str, active: bool, width: int) -> list[Span]:
    width = max(1, int(width))
    title = AREA_TITLES.get(area, area.title())
    style = AREA_TOKENS.get(area, "title")
    spans: list[Span] = [
        Span("▌ " if active else "  ", style if active else "divider"),
        Span(title, style),
    ]
    if active:
        spans.append(Span("  active", style))
    used = sum(display_width(span.text) for span in spans)
    if width <= used:
        return clip_spans(spans, width)
    if used < width:
        spans.append(Span(" " + "─" * (width - used - 1), style))
    return spans


def _kpi_blocks(data: dict) -> list[tuple[str, list[Span], int]]:
    summary = _summary(data)
    by_status = summary["by_status"]
    overall = metrics.overall_percent(data)

    def count(name: str) -> int:
        value = by_status.get(name, 0)
        return value if isinstance(value, int) else 0

    progress_style = "green" if overall >= 100 else "accent"
    blocks: list[tuple[str, list[Span], int]] = [
        (
            "Progress",
            [
                *progress_spans(overall, 8),
                Span(f" {overall}%", progress_style),
            ],
            13,
        ),
        ("Done", [Span(str(count("done")), "green")], 4),
        ("In progress", [Span(str(count("in-progress")), "blue")], 11),
        (
            "Attention",
            [
                Span(
                    str(summary["attention"]),
                    "red" if summary["attention"] else "muted",
                )
            ],
            9,
        ),
        ("Features", [Span(str(summary["features"]), "bold")], 8),
        ("Tickets", [Span(str(summary["tickets"]), "bold")], 7),
        ("Published", [Span(str(summary["published_issues"]), "bold")], 9),
    ]
    return blocks


def kpi_lines(data: dict, width: int) -> list[list[Span]]:
    width = max(1, int(width))
    blocks = _kpi_blocks(data)
    gap = 4
    while len(blocks) > 1:
        total = sum(max(len(label), value_w) for label, _, value_w in blocks)
        total += gap * (len(blocks) - 1)
        if total <= width:
            break
        blocks.pop()
    label_line: list[Span] = [Span(" ")]
    value_line: list[Span] = [Span(" ")]
    for index, (label, value_spans, value_w) in enumerate(blocks):
        inner = max(display_width(label), value_w)
        label_pad = inner - display_width(label)
        label_line.append(Span(label, "muted"))
        if label_pad:
            label_line.append(Span(" " * label_pad))
        value_used = sum(display_width(span.text) for span in value_spans)
        value_line.extend(value_spans)
        value_pad = inner - value_used
        if value_pad > 0:
            value_line.append(Span(" " * value_pad))
        if index < len(blocks) - 1:
            label_line.append(Span(" " * gap))
            value_line.append(Span(" " * gap))
    return [label_line, value_line]


FOOTER_HINTS = {
    "workspaces": "Tab areas · j/k workspace · 1-4 areas · g flow · / filter · : command · ? help · q quit",
    "board": "Tab areas · h/l column · j/k card · Enter workspaces · 1-4 areas · : command · ? help · q quit",
    "timeline": "Tab areas · j/k workspace · Enter workspaces · 1-4 areas · : command · ? help · q quit",
    "flow": "Tab areas · j/k workspace · g workspaces · 1-4 areas · : command · ? help · q quit",
}


def footer_line(
    area: str = "workspaces",
    *,
    filter_text: str = "",
    notice: str = "",
) -> list[Span]:
    spans: list[Span] = []
    if notice:
        spans.extend([Span(f"! {sanitize(notice)}", "error"), Span("   ")])
    if filter_text:
        spans.extend(
            [
                Span(f"Filter: {sanitize(filter_text)}", "accent"),
                Span("   ", "muted"),
                Span("Esc clears", "muted"),
                Span("   ", "muted"),
            ]
        )
    spans.append(Span(FOOTER_HINTS.get(area, FOOTER_HINTS["workspaces"]), "muted"))
    return spans


def prompt_line(mode: str, text: str) -> list[Span]:
    label = "Filter: " if mode == "filter" else ": "
    return [
        Span(label, "accent"),
        Span(sanitize(text), "bold"),
        Span("▌", "accent"),
    ]


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

OVERVIEW_WIDE_MIN = 92
OVERVIEW_RAIL_MIN = 108
STATUS_COL = 20


def _name_spans(slug: object, title: object, width: int) -> list[Span]:
    slug_text = sanitize(slug)
    title_text = sanitize(title)
    width = max(1, int(width))
    if display_width(slug_text) > width - 2:
        slug_text = truncate_text(slug_text, max(1, width - 2))
    remaining = width - display_width(slug_text) - 2
    spans = [Span(slug_text, "bold"), Span("  ")]
    if remaining > 0 and title_text:
        spans.append(Span(truncate_text(title_text, remaining)))
    return clip_spans(spans, width)


def _overview_fixed(width: int, show_rail: bool) -> int:
    fixed = 2 + STATUS_COL + 2 + 10 + 1 + 4 + 2 + 7
    if show_rail:
        fixed += 13 + 2
    return fixed


def _overview_row_wide(
    workspace: dict, selected: bool, width: int, show_rail: bool
) -> list[Span]:
    ws_w = max(20, width - _overview_fixed(width, show_rail))
    slug = sanitize(workspace.get("slug") or "")
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    status = str(workspace.get("status") or "unknown")
    percent = metrics.workspace_percent(workspace)
    counts = metrics.ticket_counts(workspace)
    name = _name_spans(slug, title, ws_w)
    pill = pill_spans(status, status)
    pill_width = display_width(" ".join(span.text for span in pill))
    row: list[Span] = [
        *name,
        Span("  "),
        *pill,
        Span(" " * max(0, STATUS_COL - pill_width)),
        Span("  "),
    ]
    if show_rail:
        stages = [item for item in workspace.get("stages") or [] if isinstance(item, dict)]
        row.extend([*clip_spans(stage_rail_spans(stages), 13), Span("  ")])
    row.extend(
        [
            *progress_spans(percent, 10),
            Span(" "),
            _field(f"{percent}%", 4, "muted"),
            Span("  "),
            _field(f"{counts['done']}/{counts['total']}", 7, "muted"),
        ]
    )
    return _selected(row, selected, width)


def _overview_row_narrow(workspace: dict, selected: bool, width: int) -> list[list[Span]]:
    slug = sanitize(workspace.get("slug") or "")
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    status = str(workspace.get("status") or "unknown")
    percent = metrics.workspace_percent(workspace)
    completed, total = metrics.stage_counts(workspace)
    counts = metrics.ticket_counts(workspace)
    first = [Span(slug, "bold"), Span("  "), Span(title)]
    second: list[Span] = [
        *pill_spans(status, status),
        Span("  "),
        Span(f"{completed}/{total} stages", "muted"),
        Span("  "),
        *progress_spans(percent, 6),
        Span(f" {percent}%", "muted"),
        Span("  "),
        Span(f"{counts['done']}/{counts['total']} tickets", "muted"),
    ]
    attention = workspace.get("attention")
    if isinstance(attention, dict):
        attention_style = "yellow" if attention.get("kind") == "approval" else "red"
        second.extend(
            [
                Span("  ", "muted"),
                Span("! " + sanitize(attention.get("kind") or "attention"), attention_style),
            ]
        )
    return [
        _selected(first, selected, width),
        _selected(second, selected, width),
    ]


MAX_HERO_BAR_WIDTH = 60


def _progress_panel(data: dict, width: int, bar_width: int) -> list[list[Span]]:
    summary = _summary(data)
    overall = metrics.overall_percent(data)
    inner = max(1, width - 4)
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    percents = [
        metrics.workspace_percent(item)
        for item in workspaces
        if isinstance(item, dict)
    ]
    spark: list[Span] = [Span("per workspace  ", "muted")]
    spark.extend(sparkline_spans(percents, max(1, inner - 15)))
    body = [
        [*progress_spans(overall, bar_width), Span(f" {overall}%", "bold")],
        [
            Span(
                f"{summary['workspaces']} workspaces  ·  {summary['tickets']} tickets"
                f"  ·  {summary['features']} features",
                "muted",
            )
        ],
        spark,
    ]
    return panel_lines("Overall progress", body, width)


def _status_panel(data: dict, width: int, bar_width: int) -> list[list[Span]]:
    summary = _summary(data)
    by_status = summary["by_status"]

    def count(name: str) -> int:
        value = by_status.get(name, 0)
        return value if isinstance(value, int) else 0

    done = count("done")
    active = count("in-progress")
    invalid = count("invalid") + count("invalid-done")
    attention = summary["attention"]
    bar = stacked_bar_spans(
        [(done, "green"), (active, "blue"), (invalid, "red")],
        bar_width,
    )
    legend = [
        Span("█ ", "green"),
        Span(f"done {done}   ", "muted"),
        Span("█ ", "blue"),
        Span(f"active {active}   ", "muted"),
        Span("█ ", "red"),
        Span(f"invalid {invalid}", "muted"),
    ]
    alert_line = [
        Span(
            f"! attention {attention}" if attention else "no attention needed",
            "yellow" if attention else "muted",
        ),
    ]
    return panel_lines("Workspace status", [bar, legend, alert_line], width)


def _hero_lines(data: dict, width: int) -> list[list[Span]]:
    overall = metrics.overall_percent(data)
    suffix = f" {overall}%"
    suffix_width = display_width(suffix)
    if width >= 96:
        left_w = max(40, width * 54 // 100)
        right_w = width - left_w - 4
        left_inner = max(1, left_w - 4)
        right_inner = max(1, right_w - 4)
        bar_width = max(
            0,
            min(
                MAX_HERO_BAR_WIDTH,
                left_inner - suffix_width,
                right_inner,
            ),
        )
        left = _progress_panel(data, left_w, bar_width)
        right = _status_panel(data, right_w, bar_width)
        height = max(len(left), len(right))
        lines: list[list[Span]] = []
        for row in range(height):
            left_row = left[row] if row < len(left) else clip_spans([], left_w)
            right_row = right[row] if row < len(right) else clip_spans([], right_w)
            lines.append(left_row + [Span("  ")] + right_row)
        return lines
    summary = _summary(data)
    by_status = summary["by_status"]

    def count(name: str) -> int:
        value = by_status.get(name, 0)
        return value if isinstance(value, int) else 0

    bar_width = min(MAX_HERO_BAR_WIDTH, max(0, width - suffix_width))
    if bar_width <= 0:
        return [clip_spans([Span(f"{overall}%", "bold")], width), []]
    first = [*progress_spans(overall, bar_width), Span(suffix, "bold")]
    second = stacked_bar_spans(
        [
            (count("done"), "green"),
            (count("in-progress"), "blue"),
            (count("invalid") + count("invalid-done"), "red"),
        ],
        bar_width,
    )
    return [first, second]


def overview_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines(error))
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    entries = [item for item in workspaces if isinstance(item, dict)]
    if not entries:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines

    lines.extend(_hero_lines(data, width))
    lines.append([])
    lines.append(section_rule(f"Project progress · {len(entries)} workspaces", width))
    lines.append([])
    if width >= OVERVIEW_WIDE_MIN:
        show_rail = width >= OVERVIEW_RAIL_MIN
        ws_w = max(20, width - _overview_fixed(width, show_rail))
        header: list[Span] = [
            _field("Workspace / Title", ws_w, "muted"),
            Span("  "),
            _field("Status", STATUS_COL, "muted"),
            Span("  "),
        ]
        if show_rail:
            header.extend([_field("Stages", 13, "muted"), Span("  ")])
        header.extend(
            [
                _field("Progress", 10 + 1 + 4, "muted"),
                Span("  "),
                _field("Tickets", 7, "muted"),
            ]
        )
        lines.append(header)
        for workspace in entries:
            selected = workspace.get("slug") == selected_slug
            lines.append(_overview_row_wide(workspace, selected, width, show_rail))
    else:
        for workspace in entries:
            selected = workspace.get("slug") == selected_slug
            lines.extend(_overview_row_narrow(workspace, selected, width))

    feature_entries: list[tuple[str, str, str, bool, int, int, int, str | None]] = []
    for workspace in entries:
        slug = sanitize(workspace.get("slug") or "")
        for feature in metrics.features_with_progress(workspace):
            total = feature["total"]
            done = feature["done"]
            percent = round(done * 100 / total) if total else 0
            feature_entries.append(
                (
                    sanitize(feature["id"]),
                    sanitize(feature["title"]),
                    slug,
                    feature["spec_ready"],
                    percent,
                    done,
                    total,
                    (
                        str(feature["implementation"])
                        if "implementation" in feature
                        else None
                    ),
                )
            )
    feature_lines: list[list[Span]] = []
    if feature_entries:
        id_w = min(12, max(4, max(display_width(item[0]) for item in feature_entries)))
        ticket_w = min(
            12,
            max(
                3,
                max(display_width(f"{item[5]}/{item[6]}") for item in feature_entries),
            ),
        )
        slug_w = min(24, max(display_width(item[2]) for item in feature_entries))
        spec_w = 16
        progress_w = 8
        has_impl = any(item[7] is not None for item in feature_entries)
        impl_w = 0
        if has_impl:
            impl_w = min(
                16,
                max(10, max(display_width(item[7] or "") for item in feature_entries)),
            )
        fixed = id_w + spec_w + progress_w + ticket_w + slug_w + 10
        if has_impl:
            fixed += impl_w + 2
        title_w = max(0, width - fixed)
        for (
            feature_id,
            title,
            slug,
            spec_ready,
            percent,
            done,
            total,
            impl_status,
        ) in feature_entries:
            spec_label = "[spec ready]" if spec_ready else "[spec not ready]"
            spec_style = "green" if spec_ready else "yellow"
            row = [
                _field(feature_id, id_w, "bold"),
                Span("  "),
                _field(title, title_w, "bold"),
                Span("  "),
                _field(spec_label, spec_w, spec_style),
                Span("  "),
                *progress_spans(percent, progress_w),
                Span(" "),
                _field(f"{done}/{total}", ticket_w, "muted"),
            ]
            if has_impl:
                row.extend(
                    [
                        Span("  "),
                        _field(
                            impl_status or "",
                            impl_w,
                            implementation_style(impl_status or "pending"),
                        ),
                    ]
                )
            row.extend(
                [
                    Span("   "),
                    _field(slug, slug_w, "muted"),
                ]
            )
            feature_lines.append(clip_spans(row, width))
    if feature_lines:
        lines.append([])
        lines.append(section_rule("Features", width))
        lines.append([])
        lines.extend(feature_lines)

    attention_entries = [
        (workspace, workspace.get("attention"))
        for workspace in entries
        if isinstance(workspace.get("attention"), dict)
    ]
    if attention_entries:
        lines.append([])
        lines.append(section_rule("Attention", width))
        lines.append([])
        for workspace, attention in attention_entries:
            if not isinstance(attention, dict):
                continue
            attention_style = "yellow" if attention.get("kind") == "approval" else "red"
            kind = sanitize(attention.get("kind") or "attention")
            stage = sanitize(attention.get("stage") or "")
            slug = sanitize(workspace.get("slug") or "")
            message = sanitize(attention.get("message") or "")
            row = [Span("! ", attention_style), Span(kind, attention_style)]
            if stage:
                row.append(Span(f" at {stage}", attention_style))
            row.extend(
                [
                    Span("   "),
                    Span(slug, "bold"),
                    Span("   "),
                    Span(message, attention_style),
                ]
            )
            lines.append(row)
    return lines


# ---------------------------------------------------------------------------
# Workspace detail
# ---------------------------------------------------------------------------


def _ticket_lines(ticket: dict, workspace: dict, max_width: int) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(ticket.get("status") or "")
    glyph, glyph_style = stage_glyph(status)
    acceptance = ticket.get("acceptance") if isinstance(ticket.get("acceptance"), dict) else {}
    checked = acceptance.get("checked")
    total = acceptance.get("total")
    has_acceptance = _is_int(checked) and _is_int(total) and total > 0
    indent = "    "
    prefix_width = display_width(indent) + 2 + display_width(ticket_id) + 2
    tail_spans: list[Span] = []
    phase = ticket.get("implementation")
    if isinstance(phase, str) and phase:
        tail_spans.append(
            Span(f"impl: {sanitize(phase)}", implementation_style(phase))
        )
        commit = ticket.get("implementation_commit")
        if isinstance(commit, str) and commit:
            tail_spans.extend(
                [
                    Span(" "),
                    Span(f"commit {sanitize(commit)[:8]}", "muted"),
                ]
            )
        attempts = ticket.get("implementation_attempts")
        if _is_int(attempts) and attempts > 0:
            tail_spans.extend(
                [
                    Span(" "),
                    Span(f"attempts {attempts}", "muted"),
                ]
            )
    if has_acceptance:
        if tail_spans:
            tail_spans.append(Span("  "))
        tail_spans.extend(
            [
                Span(f"{sanitize(checked)}/{sanitize(total)}", "muted"),
                Span(" "),
                *progress_spans(metrics.acceptance_percent(ticket), 6),
            ]
        )
    tail_width = display_width(plain_text([tail_spans])) if tail_spans else 0
    available = max_width - prefix_width - (tail_width + 2 if tail_width else 0)
    title_text = truncate_text(title, max(4, available))
    pad = max(0, available - display_width(title_text)) if tail_width else 0
    line: list[Span] = [
        Span(indent),
        Span(glyph + " ", glyph_style),
        Span(ticket_id, "bold"),
        Span("  "),
        Span(title_text),
    ]
    if pad:
        line.append(Span(" " * pad))
    if tail_spans:
        line.extend([Span("  "), *tail_spans])
    lines = [line]
    blocked = [sanitize(item) for item in ticket.get("blocked_by") or []]
    if blocked:
        lines.append(
            [
                Span(indent + "  blocked by " + ", ".join(blocked), "yellow"),
            ]
        )
    note = ticket.get("implementation_note")
    if isinstance(note, str) and note:
        lines.append(
            [
                Span(indent + "  impl note: ", "muted"),
                Span(
                    truncate_text(sanitize(note), max(4, max_width - len(indent) - 15)),
                    implementation_style(phase or "pending"),
                ),
            ]
        )
    issue = ticket.get("issue")
    has_issue = _is_int(issue)
    published = workspace.get("published") if isinstance(workspace.get("published"), dict) else {}
    repo = sanitize(published.get("repo") or "")
    if has_issue and repo:
        url = f"https://github.com/{repo.strip('/')}/issues/{issue}"
        lines.append([Span(indent + "  ", "muted"), Span(url, "blue")])
    elif has_issue:
        lines.append([Span(indent + "  issue #" + sanitize(issue), "muted")])
    return lines


def _feature_flow_spans(
    workspace: dict,
    feature: dict,
    feature_tickets: list[dict],
    flow: dict | None,
    width: int,
) -> list[Span]:
    ready = bool(feature.get("spec_ready"))
    planned = sum(
        1
        for ticket in feature_tickets
        if str(ticket.get("status")) == "done"
    )
    spans: list[Span] = [
        Span("    flow: ", "muted"),
        Span("Spec", "muted"),
        Span(" ✓" if ready else " !", "green" if ready else "yellow"),
        Span(" → ", "divider"),
        Span(
            f"Tickets {planned}/{len(feature_tickets)}",
            "muted",
        ),
    ]
    if flow is not None:
        overall = workspace.get("implementation")
        summary = overall if isinstance(overall, dict) else {}
        impl_status = str(summary.get("status") or "unknown")
        if impl_status == "completed":
            confirm, confirm_style = "completed", "green"
        elif summary.get("awaiting_confirmation") is True:
            confirm, confirm_style = "awaiting", "yellow"
        else:
            confirm, confirm_style = "pending", "gray"
        spans.extend(
            [
                Span(" → ", "divider"),
                Span("Implement ", "muted"),
                Span(
                    f"{flow['verified']}/{flow['total']}",
                    implementation_style(flow["status"]),
                ),
                Span(" → ", "divider"),
                Span("Confirm ", "muted"),
                Span(confirm, confirm_style),
            ]
        )
    return clip_spans(spans, width)


def detail_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines(error))

    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    workspace = _workspace(data, selected_slug)
    if not workspaces:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines
    if workspace is None:
        lines.append([Span("Select a workspace.", "muted")])
        return lines

    title = sanitize(workspace.get("title") or workspace.get("slug") or "Workspace")
    requirement = sanitize(workspace.get("requirement") or "—")
    status = sanitize(workspace.get("status") or "unknown")
    current = sanitize(workspace.get("current_stage") or "")
    lines.append([Span("◆ ", "grad2"), Span(title, "title")])
    meta: list[Span] = [
        Span(requirement, "bold"),
        Span("   "),
        *pill_spans(status, status),
    ]
    if current:
        meta.extend([Span("   stage ", "muted"), Span(current, "bold")])
    lines.append(meta)

    implementation = workspace.get("implementation")
    if isinstance(implementation, dict):
        impl_status = sanitize(implementation.get("status") or "unknown")
        problems = [
            sanitize(problem)
            for problem in implementation.get("problems") or []
            if problem
        ]
        if impl_status == "unknown" or problems:
            detail = problems[0] if problems else "implementation state unavailable"
            lines.append(
                clip_spans(
                    [
                        Span("Implementation  ", "muted"),
                        Span("unavailable/problem: " + detail, "yellow"),
                    ],
                    width,
                )
            )
        else:
            verified = implementation.get("verified", 0)
            total = implementation.get("total", 0)
            row = [
                Span("Implementation  ", "muted"),
                Span(impl_status, implementation_style(impl_status)),
                Span(f"   {verified}/{total} verified", "muted"),
            ]
            if implementation.get("awaiting_confirmation") is True:
                row.extend(
                    [
                        Span("   awaiting confirmation", "yellow"),
                    ]
                )
            lines.append(clip_spans(row, width))

    attention = workspace.get("attention")
    if isinstance(attention, dict):
        kind = sanitize(attention.get("kind") or "")
        stage = attention.get("stage")
        attention_style = "yellow" if attention.get("kind") == "approval" else "red"
        headline = [Span("! Attention   ", attention_style), Span(kind or "attention", attention_style)]
        if stage:
            headline.append(Span(f" at {sanitize(stage)}", attention_style))
        lines.append([])
        lines.append(headline)
        lines.append([Span("  " + sanitize(attention.get("message") or ""), attention_style)])

    lines.append([])
    lines.append(section_rule("Stages", width))
    lines.append([])
    stages = workspace.get("stages") if isinstance(workspace.get("stages"), list) else []
    if stages:
        for stage in stages:
            if not isinstance(stage, dict):
                continue
            stage_id = sanitize(stage.get("id") or "")
            stage_status = sanitize(stage.get("status") or "")
            glyph, glyph_style = stage_glyph(stage_status)
            lines.append(
                [
                    Span(f"  {glyph} ", glyph_style),
                    Span(f"{stage_id:<13}", "bold" if stage_status != "pending" else "muted"),
                    Span(stage_status, status_style(stage_status)),
                ]
            )
    else:
        lines.append([Span("  (no stages)", "muted")])

    features = workspace.get("features") if isinstance(workspace.get("features"), list) else []
    tickets = workspace.get("tickets") if isinstance(workspace.get("tickets"), list) else []
    tickets_by_id = {
        ticket.get("id"): ticket
        for ticket in tickets
        if isinstance(ticket, dict) and isinstance(ticket.get("id"), str)
    }
    lines.append([])
    lines.append(section_rule("Features", width))
    lines.append([])
    if not features:
        lines.append([Span("  (no features)", "muted")])
    grouped: set[str] = set()
    feature_index = 0
    for feature in features:
        if not isinstance(feature, dict):
            continue
        feature_id = sanitize(feature.get("id") or "")
        feature_title = sanitize(feature.get("title") or "")
        ready = bool(feature.get("spec_ready"))
        feature_ticket_ids = [
            item
            for item in feature.get("tickets") or []
            if isinstance(item, str)
        ]
        feature_tickets = [
            tickets_by_id[item]
            for item in feature_ticket_ids
            if item in tickets_by_id
        ]
        flow = metrics.feature_implementation(workspace, feature_ticket_ids)
        progress: list[Span] = [
            Span("▸ ", "accent"),
            Span(feature_id, "bold"),
            Span("  "),
            Span(feature_title, "bold"),
            Span("  "),
            Span("[spec ready]" if ready else "[spec not ready]", "green" if ready else "yellow"),
        ]
        if flow is not None:
            progress.extend(
                [
                    Span("  impl: ", "muted"),
                    Span(sanitize(flow["status"]), implementation_style(flow["status"])),
                ]
            )
            if flow["total"]:
                percent = round(flow["verified"] * 100 / flow["total"])
                progress.extend(
                    [
                        Span("   "),
                        *progress_spans(percent, 6),
                        Span(f" {flow['verified']}/{flow['total']} verified", "muted"),
                    ]
                )
        elif feature_tickets:
            done = sum(
                1 for item in feature_tickets if str(item.get("status")) == "done"
            )
            percent = round(done * 100 / len(feature_tickets))
            progress.extend(
                [
                    Span("   "),
                    *progress_spans(percent, 6),
                    Span(f" {done}/{len(feature_tickets)}", "muted"),
                ]
            )
        if feature_index:
            lines.append([])
        feature_index += 1
        lines.append(progress)
        lines.append(
            _feature_flow_spans(
                workspace,
                feature,
                feature_tickets,
                flow,
                max(12, width - 1),
            )
        )
        if not feature_tickets:
            lines.append([Span("    (no tickets)", "muted")])
        for ticket in feature_tickets:
            grouped.add(str(ticket.get("id")))
            lines.extend(_ticket_lines(ticket, workspace, max(12, width - 1)))

    ungrouped = [
        ticket
        for ticket in tickets
        if isinstance(ticket, dict) and ticket.get("id") not in grouped
    ]
    if ungrouped:
        lines.append([])
        lines.append(section_rule("Other tickets", width))
        lines.append([])
        for ticket in ungrouped:
            lines.extend(_ticket_lines(ticket, workspace, max(12, width - 1)))
    if not features and not tickets:
        lines.append(section_rule("Tickets", width))
        lines.append([])
        lines.append([Span("  (no tickets)", "muted")])
    return lines


# ---------------------------------------------------------------------------
# Dependency flow (Flow area)
# ---------------------------------------------------------------------------


def _graph_header(workspace: dict, include_title: bool = True) -> list[Span]:
    title = sanitize(workspace.get("title") or workspace.get("slug") or "Workspace")
    if not include_title:
        return [Span("◆ ", "grad2"), Span(title, "bold")]
    return [Span("◆ ", "grad2"), Span("Ticket flow", "title"), Span("  ·  "), Span(title, "bold")]


def _node_spans(ticket: dict, workspace: dict | None = None) -> list[Span]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(metrics.ticket_phase(ticket, workspace))
    spans = [
        Span("  ▸ ", "accent"),
        Span(ticket_id, "bold"),
        Span("  " + title),
        Span("  "),
        *pill_spans(status, status),
    ]
    commit = ticket.get("implementation_commit")
    if isinstance(commit, str) and commit:
        spans.extend(
            [
                Span("  commit ", "muted"),
                Span(sanitize(commit)[:8], "muted"),
            ]
        )
    return spans


def _graph_missing_lines(layout: GraphLayout) -> list[list[Span]]:
    if not layout.missing:
        return []
    lines: list[list[Span]] = [[Span("Missing references", "yellow")]]
    for dependent, blocker in layout.missing:
        lines.append(
            [
                Span("  ", "yellow"),
                Span(f"{sanitize(dependent)} blocked by {sanitize(blocker)} (missing)", "yellow"),
            ]
        )
    return lines


def _graph_wide_lines(
    layout: GraphLayout, workspace: dict | None = None
) -> list[list[Span]]:
    lines: list[list[Span]] = []
    if layout.cycle_nodes:
        lines.append(
            [
                Span("Cycle detected among: ", "red"),
                Span(", ".join(sanitize(item) for item in layout.cycle_nodes), "red"),
            ]
        )
    outgoing: dict[str, list[str]] = {}
    for source, target in layout.edges:
        outgoing.setdefault(source, []).append(target)
    for level_index, nodes in enumerate(layout.levels):
        if level_index:
            lines.append([])
        lines.append(
            [
                Span(f"Level {level_index}", "accent"),
                Span(f"   {len(nodes)} tickets", "muted"),
            ]
        )
        for ticket in nodes:
            lines.append(_node_spans(ticket, workspace))
            ticket_id = sanitize(ticket.get("id") or "")
            for target in outgoing.get(str(ticket.get("id")), []):
                lines.append([Span(f"      ↳ {ticket_id} ──▶ {sanitize(target)}", "muted")])
    missing = _graph_missing_lines(layout)
    if missing:
        lines.append([])
        lines.extend(missing)
    return lines


def _graph_narrow_lines(
    layout: GraphLayout, workspace: dict | None = None
) -> list[list[Span]]:
    lines: list[list[Span]] = []
    if layout.cycle_nodes:
        lines.append(
            [
                Span("Cycle detected among: ", "red"),
                Span(", ".join(sanitize(item) for item in layout.cycle_nodes), "red"),
            ]
        )
    for level_index, nodes in enumerate(layout.levels):
        if level_index:
            lines.append([])
        lines.append(
            [
                Span(f"Level {level_index}", "accent"),
                Span(f"   {len(nodes)} tickets", "muted"),
            ]
        )
        for ticket in nodes:
            ticket_id = sanitize(ticket.get("id") or "")
            title = sanitize(ticket.get("title") or "")
            status = sanitize(metrics.ticket_phase(ticket, workspace))
            spans = [
                Span("  ▸ ", "accent"),
                Span(ticket_id, "bold"),
                Span("  " + title),
                Span("  "),
                *pill_spans(status, status),
            ]
            commit = ticket.get("implementation_commit")
            if isinstance(commit, str) and commit:
                spans.extend(
                    [
                        Span("  commit ", "muted"),
                        Span(sanitize(commit)[:8], "muted"),
                    ]
                )
            lines.append(spans)
            blockers = [sanitize(item) for item in ticket.get("blocked_by") or []]
            lines.append(
                [Span("      blocked by: " + (", ".join(blockers) if blockers else "none"), "muted")]
            )
    missing = _graph_missing_lines(layout)
    if missing:
        lines.append([])
        lines.extend(missing)
    return lines


def graph_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
    include_title: bool = True,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines(error))
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    workspace = _workspace(data, selected_slug)
    if not workspaces:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines
    if workspace is None:
        lines.append([Span("Select a workspace.", "muted")])
        return lines

    lines.append(_graph_header(workspace, include_title=include_title))
    tickets = workspace.get("tickets") if isinstance(workspace.get("tickets"), list) else []
    if not tickets:
        lines.append([Span("No tickets in this workspace.", "muted")])
        return lines
    layout = build_graph(workspace)
    lines.append([])
    if width < 60:
        lines.extend(_graph_narrow_lines(layout, workspace))
    else:
        lines.extend(_graph_wide_lines(layout, workspace))
    return lines


# ---------------------------------------------------------------------------
# Board (Kanban)
# ---------------------------------------------------------------------------

BOARD_WIDE_MIN = 64


def _board_card_lines(
    ticket: dict,
    col_w: int,
    selected: bool = False,
    *,
    workspace: dict | None = None,
) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = ticket.get("title") or ""
    feature = sanitize(ticket.get("feature") or "")
    status = metrics.ticket_phase(ticket, workspace)
    status = sanitize(status)
    glyph, glyph_style = stage_glyph(status)
    percent = metrics.acceptance_percent(ticket)
    acceptance = ticket.get("acceptance") if isinstance(ticket.get("acceptance"), dict) else {}
    blocked = [sanitize(item) for item in ticket.get("blocked_by") or []]

    content: list[list[Span]] = []
    head: list[Span] = [Span(ticket_id, "bold")]
    if feature:
        head.extend([Span("  " + feature, "muted")])
    else:
        head.extend([Span("  " + glyph, glyph_style)])
    content.append(head)
    phase = ticket.get("implementation")
    if isinstance(phase, str) and phase:
        mark = {
            "pending": "○",
            "in-progress": "◐",
            "verified": "✓",
            "failed": "✗",
            "blocked": "!",
            "unknown": "?",
        }.get(phase, "•")
        content.append(
            [
                Span(
                    f"{mark} {sanitize(phase)}",
                    implementation_style(phase),
                )
            ]
        )
        commit = ticket.get("implementation_commit")
        if isinstance(commit, str) and commit:
            content.append(
                [Span(f"commit {sanitize(commit)[:8]}", "muted")]
            )
    for line in wrap_display(title, max(1, col_w), max_lines=2):
        content.append([Span(line)])
    if percent is not None:
        checked = acceptance.get("checked", 0)
        total = acceptance.get("total", 0)
        content.append(
            [
                *progress_spans(percent, 5),
                Span(f" {sanitize(checked)}/{sanitize(total)}", "muted"),
            ]
        )
    if blocked:
        for line in wrap_display(
            "blocked by " + ", ".join(blocked), max(1, col_w), max_lines=2
        ):
            content.append([Span(line, "yellow")])
    rows = [clip_spans(line, col_w) for line in content]
    if selected:
        rows = [
            [Span(span.text, "selected") for span in row]
            for row in rows
        ]
    return rows


def board_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
    selection: tuple[int, int] | None = None,
    include_title: bool = True,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines(error))
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    if not workspaces:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines
    workspace = _workspace(data, selected_slug)
    if workspace is None:
        lines.append([Span("Select a workspace.", "muted")])
        return lines
    title = sanitize(workspace.get("title") or workspace.get("slug") or "Workspace")
    counts = metrics.ticket_counts(workspace)
    implementation = metrics.uses_implementation(workspace)
    heading: list[Span] = [Span("◆ ", "grad2")]
    if include_title:
        heading.extend([Span("Board", "title"), Span("  ·  ")])
    count_label = (
        f"{counts.get('verified', 0)}/{counts['total']} tickets verified"
        if implementation
        else f"{counts['done']}/{counts['total']} tickets done"
    )
    heading.extend(
        [
            Span(title, "bold"),
            Span(f"   {count_label}", "muted"),
        ]
    )
    lines.append(heading)
    columns = metrics.ticket_columns(workspace)
    if counts["total"] == 0:
        lines.append([])
        lines.append([Span("No tickets in this workspace.", "muted")])
        return lines
    lines.append([])

    def column_parts(
        status: str, label: str, tickets: list[dict], col_index: int, panel_w: int
    ) -> tuple[list[Span], list[list[Span]]]:
        inner = max(4, panel_w - 4)
        body: list[list[Span]] = []
        if not tickets:
            body.append([Span("(none)", "muted")])
        for row_index, ticket in enumerate(tickets):
            if body:
                body.append([])
            selected = selection == (col_index, row_index)
            body.extend(
                _board_card_lines(
                    ticket, inner, selected, workspace=workspace
                )
            )
        title_spans: list[Span] = [
            *pill_spans(label, status),
            Span(f" {len(tickets)}", "muted"),
        ]
        return title_spans, body

    if width >= BOARD_WIDE_MIN:
        gap = 2
        col_w = max(14, (width - gap * (len(columns) - 1)) // len(columns))
        parts = [
            column_parts(status, label, tickets, col_index, col_w)
            for col_index, (status, label, tickets) in enumerate(columns)
        ]
        body_height = max(len(body) for _, body in parts)
        blocks = []
        for title_spans, body in parts:
            while len(body) < body_height:
                body.append([])
            blocks.append(panel_lines(title_spans, body, col_w))
        height = max(len(block) for block in blocks)
        for row in range(height):
            line: list[Span] = []
            for index, block in enumerate(blocks):
                if index:
                    line.append(Span(" " * gap))
                cell = block[row] if row < len(block) else clip_spans([], col_w)
                line.extend(cell)
            lines.append(line)
        return lines

    for col_index, (status, label, tickets) in enumerate(columns):
        title_spans, body = column_parts(status, label, tickets, col_index, width)
        lines.extend(panel_lines(title_spans, body, width))
        lines.append([])
    return lines


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------


def _timeline_row_wide(workspace: dict, selected: bool, width: int) -> list[Span]:
    # gap + status 20 + gap + rail 13 + gap + tasks 7 + gap + pct 4 + gap + bar 10
    fixed = 2 + STATUS_COL + 2 + 13 + 2 + 7 + 2 + 4 + 2 + 10
    name_w = max(20, width - fixed)
    slug = sanitize(workspace.get("slug") or "")
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    status = str(workspace.get("status") or "unknown")
    stages = [item for item in workspace.get("stages") or [] if isinstance(item, dict)]
    percent = metrics.workspace_percent(workspace)
    counts = metrics.ticket_counts(workspace)
    name = _name_spans(slug, title, name_w)
    pill = pill_spans(status, status)
    pill_width = display_width(pill[0].text)
    row = [
        *name,
        Span("  "),
        *pill,
        Span(" " * max(0, STATUS_COL - pill_width)),
        Span("  "),
        *clip_spans(stage_rail_spans(stages), 13),
        Span("  "),
        _field(f"{counts['done']}/{counts['total']}", 7, "muted"),
        Span("  "),
        _field(f"{percent}%", 4, "muted"),
        Span("  "),
        *progress_spans(percent, 10),
    ]
    return _selected(row, selected, width)


def _timeline_row_narrow(workspace: dict, selected: bool, width: int) -> list[list[Span]]:
    slug = sanitize(workspace.get("slug") or "")
    status = str(workspace.get("status") or "unknown")
    stages = [item for item in workspace.get("stages") or [] if isinstance(item, dict)]
    percent = metrics.workspace_percent(workspace)
    counts = metrics.ticket_counts(workspace)
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    first = [
        Span(slug, "bold"),
        Span("  "),
        Span(title),
        Span("   "),
        *pill_spans(status, status),
    ]
    second: list[Span] = [
        Span("  "),
        *stage_rail_spans(stages),
        Span("   "),
        *progress_spans(percent, 8),
        Span(f" {percent}%", "muted"),
        Span(f"   {counts['done']}/{counts['total']} tickets", "muted"),
    ]
    return [
        _selected(first, selected, width),
        _selected(second, selected, width),
    ]


def timeline_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
    include_title: bool = True,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines(error))
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    entries = [item for item in workspaces if isinstance(item, dict)]
    if not entries:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines
    if include_title:
        lines.append([Span("◆ ", "grad2"), Span("Timeline", "title"), Span("  Stage progress", "muted")])
        lines.append([])
    lines.append(
        [
            Span("✓ ", "green"),
            Span("approved/verified   ", "muted"),
            Span("◐ ", "blue"),
            Span("in progress   ", "muted"),
            Span("◐ ", "yellow"),
            Span("awaiting approval   ", "muted"),
            Span("○ ", "gray"),
            Span("pending   ", "muted"),
            Span("! ", "red"),
            Span("needs attention", "muted"),
        ]
    )
    lines.append([])
    if width >= 110:
        fixed = 2 + STATUS_COL + 2 + 13 + 2 + 7 + 2 + 4 + 2 + 10
        name_w = max(20, width - fixed)
        lines.append(
            [
                _field("Workspace / Title", name_w, "muted"),
                Span("  "),
                _field("Status", STATUS_COL, "muted"),
                Span("  "),
                _field("Stages", 13, "muted"),
                Span("  "),
                _field("Tickets", 7, "muted"),
                Span("  "),
                _field("Pct", 4, "muted"),
                Span("  "),
                _field("Progress", 10, "muted"),
            ]
        )
        for workspace in entries:
            selected = workspace.get("slug") == selected_slug
            lines.append(_timeline_row_wide(workspace, selected, width))
    else:
        for workspace in entries:
            selected = workspace.get("slug") == selected_slug
            lines.extend(_timeline_row_narrow(workspace, selected, width))
    return lines


# ---------------------------------------------------------------------------
# Help modal
# ---------------------------------------------------------------------------

HELP_SECTIONS = (
    (
        "Areas",
        (
            ("Tab / Shift-Tab", "cycle active area"),
            ("1-4", "focus Workspaces, Board, Timeline, Flow"),
            ("Enter", "focus Workspaces from Board or Timeline"),
            ("g", "toggle Flow focus"),
        ),
    ),
    (
        "Navigate",
        (
            ("j/k", "move workspace or board card"),
            ("h/l", "move across board columns"),
            ("PgUp/PgDn", "scroll page"),
        ),
    ),
    (
        "Actions",
        (
            ("/", "filter workspaces"),
            (":", "command palette"),
            ("?", "this help"),
            ("r", "refresh"),
            ("q", "quit"),
        ),
    ),
    (
        "Commands",
        (
            (":workspaces", "focus an area by name"),
            (":overview", "scroll to the top"),
            (":theme <name>", "apply a theme by name"),
            (":theme / :themes", "open the theme selector"),
        ),
    ),
)


def help_lines() -> list[list[Span]]:
    lines: list[list[Span]] = []
    for section, entries in HELP_SECTIONS:
        if lines:
            lines.append([])
        lines.append([Span(section, "accent")])
        for key, description in entries:
            lines.append(
                [
                    Span("  "),
                    _field(key, 16, "bold"),
                    Span(description, "plain"),
                ]
            )
    names = list(theme.theme_names())
    if names:
        lines.append([])
        lines.append([Span("Themes", "accent")])
        chunk = ""
        for name in names:
            candidate = name if not chunk else f"{chunk}, {name}"
            if len(candidate) > 54 and chunk:
                lines.append([Span("  " + chunk, "plain")])
                chunk = name
            else:
                chunk = candidate
        if chunk:
            lines.append([Span("  " + chunk, "plain")])
    return lines


def theme_selector_lines(
    current: str,
    *,
    max_rows: int | None = None,
) -> list[list[Span]]:
    names = list(theme.theme_names())
    if not names:
        return [[Span("(no themes)", "muted")]]
    selected = names.index(current) if current in names else 0
    labels: list[list[Span]] = []
    for index, name in enumerate(names):
        resolved = theme.resolve(name)
        label = sanitize(resolved.label if resolved is not None else name)
        active = index == selected
        marker = "▸ " if active else "  "
        style = "selected" if active else "plain"
        labels.append([Span(marker + label, style)])
    limit = None if max_rows is None else max(0, int(max_rows))
    if limit and len(labels) > limit:
        start = max(0, min(selected - limit // 2, len(labels) - limit))
        labels = labels[start : start + limit]
    return labels


def modal_box_lines(title: str, body: list[list[Span]], max_width: int) -> list[list[Span]]:
    max_width = max(1, int(max_width))
    if max_width < 10:
        return [clip_spans(line, max_width) for line in body]
    inner_w = max(4, min(64, max_width - 4))
    box_w = inner_w + 4
    title_text = truncate_text(title, max(1, inner_w - 2))
    title_used = display_width(title_text)
    remaining = max(0, box_w - 5 - title_used)
    top = [
        Span("╭─ ", "border"),
        Span(title_text, "accent"),
        Span(" " + "─" * remaining + "╮", "border"),
    ]
    lines: list[list[Span]] = [clip_spans(top, box_w)]
    for row in body or [[Span("")]]:
        lines.append(
            [Span("│ ", "border")]
            + clip_spans(row, inner_w)
            + [Span(" │", "border")]
        )
    lines.append(clip_spans([Span("╰" + "─" * (box_w - 2) + "╯", "border")], box_w))
    return lines


# ---------------------------------------------------------------------------
# Content dispatch and full screen
# ---------------------------------------------------------------------------


TWO_COLUMN_MIN = 96
LEFT_MIN = 32
LEFT_MAX = 44
COLUMN_SEPARATOR = " │ "


def column_widths(width: int) -> tuple[int, int]:
    width = max(1, int(width))
    if width < TWO_COLUMN_MIN:
        return (0, width)
    left_width = min(LEFT_MAX, max(LEFT_MIN, width * 34 // 100))
    right_width = width - left_width - len(COLUMN_SEPARATOR)
    if right_width < 24:
        return (0, width)
    return (left_width, right_width)


def _pack_blocks(blocks: list[list[Span]], width: int) -> list[list[Span]]:
    width = max(1, int(width))
    lines: list[list[Span]] = []
    current: list[Span] = []
    used = 0
    for block in blocks:
        block_w = sum(display_width(span.text) for span in block)
        gap_w = 3 if current else 0
        if current and used + gap_w + block_w > width:
            lines.append(current)
            current = []
            used = 0
            gap_w = 0
        if current:
            current.append(Span(" · ", "divider"))
            used += gap_w
        current.extend(block)
        used += block_w
    if current:
        lines.append(current)
    return [clip_spans(line, width) for line in lines]


def _panel_header(title: str, width: int, style: str = "accent") -> list[Span]:
    width = max(1, int(width))
    spans = [Span("▌ ", style), Span(title, style)]
    used = sum(display_width(span.text) for span in spans)
    if width <= used:
        return clip_spans(spans, width)
    return clip_spans(
        spans + [Span(" " + "─" * (width - used - 1), "divider")],
        width,
    )


def _left_project_lines(
    data: dict,
    project: Path | str | None,
    width: int,
    *,
    error: str | None = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    summary = _summary(data)
    by_status = summary["by_status"]

    def count(name: str) -> int:
        value = by_status.get(name, 0)
        return value if isinstance(value, int) else 0

    overall = metrics.overall_percent(data)
    status = project_status(data)
    lines: list[list[Span]] = [_panel_header("PROJECT", width)]
    if error:
        lines.extend(_error_lines(error))
    lines.append(
        clip_spans(
            [
                Span("◆ ", "grad2"),
                Span("sek", "bold"),
                Span("   "),
                *pill_spans(status, status),
            ],
            width,
        )
    )
    lines.append(
        clip_spans(
            [Span("project ", "muted"), Span(sanitize(project), "bold")],
            width,
        )
    )
    lines.append(
        clip_spans(
            [Span("updated ", "muted"), Span(sanitize(last_updated(data)), "muted")],
            width,
        )
    )
    lines.append([])
    label = "Progress "
    suffix = f" {overall}%"
    bar_width = width - display_width(label) - display_width(suffix)
    if bar_width >= 1:
        lines.append(
            clip_spans(
                [
                    Span(label, "muted"),
                    *progress_spans(overall, bar_width),
                    Span(suffix, "bold"),
                ],
                width,
            )
        )
    else:
        lines.append(
            clip_spans(
                [Span(label, "muted"), Span(f"{overall}%", "bold")],
                width,
            )
        )
    lines.extend(
        _pack_blocks(
            [
                [Span("Done ", "muted"), Span(str(count("done")), "green")],
                [
                    Span("In progress ", "muted"),
                    Span(str(count("in-progress")), "blue"),
                ],
                [
                    Span("Attention ", "muted"),
                    Span(
                        str(summary["attention"]),
                        "red" if summary["attention"] else "muted",
                    ),
                ],
                [Span("Features ", "muted"), Span(str(summary["features"]), "bold")],
                [Span("Tickets ", "muted"), Span(str(summary["tickets"]), "bold")],
                [
                    Span("Published ", "muted"),
                    Span(str(summary["published_issues"]), "bold"),
                ],
            ],
            width,
        )
    )
    done = count("done")
    active = count("in-progress")
    invalid = count("invalid") + count("invalid-done")
    status_bar_width = max(1, width - display_width("Status "))
    lines.append(
        clip_spans(
            [
                Span("Status ", "muted"),
                *stacked_bar_spans(
                    [(done, "green"), (active, "blue"), (invalid, "red")],
                    status_bar_width,
                ),
            ],
            width,
        )
    )
    lines.append(
        clip_spans(
            [
                Span("█ ", "green"),
                Span(f"done {done}  ", "muted"),
                Span("█ ", "blue"),
                Span(f"active {active}  ", "muted"),
                Span("█ ", "red"),
                Span(f"invalid {invalid}", "muted"),
            ],
            width,
        )
    )
    project_implementation = _project_implementation_summary(data)
    if project_implementation is not None:
        impl_status = str(project_implementation["status"])
        if impl_status == "unknown":
            lines.append(
                clip_spans(
                    [
                        Span("Implementation  ", "muted"),
                        Span("unavailable/problem", "yellow"),
                    ],
                    width,
                )
            )
        else:
            lines.append(
                clip_spans(
                    [
                        Span("Implementation  ", "muted"),
                        Span(impl_status, implementation_style(impl_status)),
                        Span(
                            f"  {project_implementation['verified']}/"
                            f"{project_implementation['total']} verified",
                            "muted",
                        ),
                    ],
                    width,
                )
            )
    return lines


def _updated_label(value: object) -> str:
    text = sanitize(value or "")
    if len(text) >= 16 and text[4] == "-" and text[10] in ("T", " "):
        return f"{text[5:7]}-{text[8:10]} {text[11:16]}"
    return text[:11] if text else "n/a"


def _workspace_list_row(workspace: dict, selected: bool, width: int) -> list[Span]:
    width = max(1, int(width))
    slug = sanitize(workspace.get("slug") or "")
    status = str(workspace.get("status") or "unknown")
    attention = workspace.get("attention")
    updated = _updated_label(workspace.get("updated_at"))
    progress = _stage_progress(workspace)
    tail: list[Span] = []
    if isinstance(attention, dict):
        attention_style = "yellow" if attention.get("kind") == "approval" else "red"
        tail.extend([Span("!", attention_style), Span(" ")])
    tail.extend([Span(updated, "muted"), Span(" "), Span(progress, "muted")])
    tail_width = sum(display_width(span.text) for span in tail)
    slug_width = max(1, width - 4 - tail_width)
    slug_text = truncate_text(slug, slug_width)
    slug_pad = max(0, slug_width - display_width(slug_text))
    spans: list[Span] = [
        Span("▌ " if selected else "  ", "accent" if selected else "divider"),
        Span("●", status_style(status)),
        Span(" "),
        Span(slug_text, "bold"),
    ]
    if slug_pad:
        spans.append(Span(" " * slug_pad))
    spans.extend(tail)
    return _selected(spans, selected, width)


def _left_workspaces_header(active: bool, width: int) -> list[Span]:
    width = max(1, int(width))
    style = "area_workspaces"
    spans: list[Span] = [
        Span("▌ " if active else "  ", style if active else "divider"),
        Span("WORKSPACES", style),
    ]
    if active:
        spans.append(Span("  active", style))
    used = sum(display_width(span.text) for span in spans)
    if width <= used:
        return clip_spans(spans, width)
    return clip_spans(
        spans + [Span(" " + "─" * (width - used - 1), style)],
        width,
    )


def _left_workspace_lines(
    data: dict,
    selected_slug: str | None,
    width: int,
    *,
    height: int | None = None,
    active: bool = False,
) -> list[list[Span]]:
    width = max(1, int(width))
    lines: list[list[Span]] = [_left_workspaces_header(active, width)]
    ordered = metrics.ordered_workspaces(data)
    rows: list[list[Span]] = []
    selected_indices: list[int] = []
    if not ordered:
        rows.append(clip_spans([Span("  (none)", "muted")], width))
    for workspace in ordered:
        raw_slug = workspace.get("slug")
        selected = isinstance(raw_slug, str) and raw_slug == selected_slug
        if selected:
            selected_indices.append(len(rows))
        rows.append(_workspace_list_row(workspace, selected, width))
    if height is None:
        return lines + rows

    capacity = max(0, int(height))
    if capacity <= len(lines):
        return lines[:capacity]
    available = capacity - len(lines)
    if len(rows) <= available:
        return lines + rows
    if available == 1:
        if selected_indices and rows:
            return lines + [rows[min(selected_indices[0], len(rows) - 1)]]
        return lines + rows[:1]
    content_cap = max(1, available - 2)
    total = len(rows)
    start_row = 0
    if selected_indices:
        selected_index = min(selected_indices)
        ideal = selected_index - max(0, (content_cap - 1) // 2)
        start_row = max(0, min(ideal, max(0, total - content_cap)))
        if selected_index >= start_row + content_cap:
            start_row = max(0, selected_index - content_cap + 1)
        if selected_index < start_row:
            start_row = selected_index
    window = rows[start_row : start_row + content_cap]
    visible: list[list[Span]] = []
    if start_row > 0:
        visible.append(clip_spans([Span("▲ more", "muted")], width))
    visible.extend(window)
    if start_row + len(window) < total:
        visible.append(clip_spans([Span("▼ more", "muted")], width))
    if len(visible) > available:
        top_hidden = start_row > 0
        bottom_hidden = start_row + len(window) < total
        if top_hidden and bottom_hidden and available >= 2:
            window = window[: available - 1]
            visible = [clip_spans([Span("▲▼ more", "muted")], width)] + window
        else:
            visible = visible[:available]
    return lines + visible


def left_column_lines(
    data: dict,
    project: Path | str | None,
    selected_slug: str | None,
    *,
    width: int = 36,
    height: int = 20,
    error: str | None = None,
    active: bool = False,
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(0, int(height))
    if height <= 0:
        return []
    project_lines = _left_project_lines(data, project, width, error=error)
    if len(project_lines) >= height:
        return project_lines[:height]
    lines = list(project_lines)
    lines.append([])
    available = height - len(lines)
    if available <= 0:
        return lines[:height]
    lines.extend(
        _left_workspace_lines(
            data,
            selected_slug,
            width,
            height=available,
            active=active,
        )
    )
    return lines[:height]


def _right_area_lines(
    area: str,
    data: dict,
    selected_slug: str | None,
    *,
    width: int,
    board_selection: tuple[int, int] | None,
) -> list[list[Span]]:
    if area == "workspaces":
        return detail_lines(data, selected_slug, error=None, width=width)
    if area == "board":
        return board_lines(
            data,
            selected_slug,
            error=None,
            width=width,
            selection=board_selection,
            include_title=False,
        )
    if area == "timeline":
        return timeline_lines(
            data,
            selected_slug,
            error=None,
            width=width,
            include_title=False,
        )
    return graph_lines(
        data,
        selected_slug,
        error=None,
        width=width,
        include_title=False,
    )


def area_layout(
    data: dict | None,
    selected_slug: str | None,
    *,
    width: int = 80,
    active_area: str = "workspaces",
    board_selection: tuple[int, int] | None = None,
) -> tuple[list[list[Span]], dict[str, int]]:
    payload = data if isinstance(data, dict) else {}
    width = max(1, int(width))
    lines: list[list[Span]] = []
    offsets: dict[str, int] = {}
    for area in AREA_TITLES:
        if lines:
            lines.append([])
        offsets[area] = len(lines)
        active = area != "workspaces" and area == active_area
        lines.append(area_header(area, active, width))
        lines.extend(
            _right_area_lines(
                area,
                payload,
                selected_slug,
                width=width,
                board_selection=board_selection,
            )
        )
    return lines, offsets


def single_column_layout(
    data: dict | None,
    project: Path | str | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
    active_area: str = "workspaces",
    board_selection: tuple[int, int] | None = None,
) -> tuple[list[list[Span]], dict[str, int]]:
    payload = data if isinstance(data, dict) else {}
    width = max(1, int(width))
    project_path = project if project is not None else payload.get("project", "")
    lines: list[list[Span]] = list(
        _left_project_lines(payload, project_path, width, error=error)
    )
    if lines:
        lines.append([])
    lines.extend(
        _left_workspace_lines(
            payload,
            selected_slug,
            width,
            active=active_area == "workspaces",
        )
    )
    if lines:
        lines.append([])
    area_lines, area_offsets = area_layout(
        payload,
        selected_slug,
        width=width,
        active_area=active_area,
        board_selection=board_selection,
    )
    base = len(lines)
    lines.extend(area_lines)
    offsets = {area: base + offset for area, offset in area_offsets.items()}
    return lines, offsets


def page_layout(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
    active_area: str = "workspaces",
    board_selection: tuple[int, int] | None = None,
) -> tuple[list[list[Span]], dict[str, int]]:
    payload = data if isinstance(data, dict) else {}
    return single_column_layout(
        payload,
        payload.get("project", ""),
        selected_slug,
        error=error,
        width=width,
        active_area=active_area,
        board_selection=board_selection,
    )


def page_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
    active_area: str = "workspaces",
    board_selection: tuple[int, int] | None = None,
) -> list[list[Span]]:
    lines, _ = page_layout(
        data,
        selected_slug,
        error=error,
        width=width,
        active_area=active_area,
        board_selection=board_selection,
    )
    return lines


FRAME_PADDING = 1
FRAME_MIN_WIDTH = 2 + 2 * FRAME_PADDING + 1
FRAME_MIN_HEIGHT = 2 + 2 * FRAME_PADDING + 1


def frame_inner_size(width: int, height: int) -> tuple[int, int]:
    """Return the drawable area inside the outer frame and its padding."""
    width = max(1, int(width))
    height = max(1, int(height))
    if width >= FRAME_MIN_WIDTH and height >= FRAME_MIN_HEIGHT:
        return (
            width - 2 - 2 * FRAME_PADDING,
            height - 2 - 2 * FRAME_PADDING,
        )
    return width, height


def _frame_lines(
    lines: list[list[Span]], width: int, height: int
) -> list[list[Span]]:
    inner_width = width - 2
    content_width = inner_width - 2 * FRAME_PADDING
    inner_height = height - 2 - 2 * FRAME_PADDING
    pad = Span(" " * FRAME_PADDING)
    blank_row = [Span("│", "border"), Span(" " * inner_width), Span("│", "border")]
    framed: list[list[Span]] = [
        clip_spans([Span("╭" + "─" * inner_width + "╮", "border")], width)
    ]
    for _ in range(FRAME_PADDING):
        framed.append(clip_spans(blank_row, width))
    for row in range(inner_height):
        inner = lines[row] if row < len(lines) else []
        framed.append(
            clip_spans(
                [
                    Span("│", "border"),
                    pad,
                    *clip_spans(inner, content_width),
                    pad,
                    Span("│", "border"),
                ],
                width,
            )
        )
    for _ in range(FRAME_PADDING):
        framed.append(clip_spans(blank_row, width))
    framed.append(
        clip_spans([Span("╰" + "─" * inner_width + "╯", "border")], width)
    )
    return framed


def _screen_lines(
    data: dict | None,
    *,
    project: Path | str,
    selected_slug: str | None,
    scroll: int,
    error: str | None,
    width: int,
    height: int,
    active_area: str,
    board_selection: tuple[int, int] | None,
    filter_text: str,
    notice: str,
    prompt: tuple[str, str] | None,
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    payload = data if isinstance(data, dict) else {}
    footer_spans = (
        prompt_line(prompt[0], prompt[1])
        if prompt is not None
        else footer_line(active_area, filter_text=filter_text, notice=notice)
    )
    footer = clip_spans(footer_spans, width)
    if height == 1:
        return [footer]

    main_rows = main_height(height, width)
    lines: list[list[Span]] = []
    if main_rows <= 0:
        return [clip_spans([], width), footer][:height]

    left_width, right_width = column_widths(width)
    if left_width:
        left_column = left_column_lines(
            payload,
            project,
            selected_slug,
            width=left_width,
            height=main_rows,
            error=error,
            active=active_area == "workspaces",
        )
        right_column, _ = area_layout(
            payload,
            selected_slug,
            width=right_width,
            active_area=active_area,
            board_selection=board_selection,
        )
        offset = max(
            0,
            min(int(scroll), max(0, len(right_column) - main_rows)),
        )
        for row in range(main_rows):
            left = (
                left_column[row]
                if row < len(left_column)
                else clip_spans([], left_width)
            )
            right_index = offset + row
            right = (
                right_column[right_index]
                if right_index < len(right_column)
                else clip_spans([], right_width)
            )
            combined = (
                clip_spans(left, left_width)
                + [Span(COLUMN_SEPARATOR, "divider")]
                + clip_spans(right, right_width)
            )
            lines.append(clip_spans(combined, width))
    else:
        detail, _ = single_column_layout(
            payload,
            project,
            selected_slug,
            error=error,
            width=width,
            active_area=active_area,
            board_selection=board_selection,
        )
        offset = max(0, min(int(scroll), max(0, len(detail) - main_rows)))
        for row in range(main_rows):
            detail_row = detail[offset + row] if offset + row < len(detail) else []
            lines.append(clip_spans(detail_row, width))
    lines.append(clip_spans([], width))
    lines.append(footer)
    return lines[:height]


def render_screen(
    data: dict | None,
    *,
    project: Path | str,
    selected_slug: str | None = None,
    scroll: int = 0,
    error: str | None = None,
    width: int = 100,
    height: int = 30,
    active_area: str = "workspaces",
    board_selection: tuple[int, int] | None = None,
    filter_text: str = "",
    notice: str = "",
    prompt: tuple[str, str] | None = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    framed = width >= FRAME_MIN_WIDTH and height >= FRAME_MIN_HEIGHT
    inner_width, inner_height = frame_inner_size(width, height)
    lines = _screen_lines(
        data,
        project=project,
        selected_slug=selected_slug,
        scroll=scroll,
        error=error,
        width=inner_width,
        height=inner_height,
        active_area=active_area,
        board_selection=board_selection,
        filter_text=filter_text,
        notice=notice,
        prompt=prompt,
    )
    if not framed:
        return lines
    return _frame_lines(lines, width, height)
