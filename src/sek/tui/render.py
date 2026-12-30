"""Pure terminal rendering for the planning tracker TUI.

Everything here returns plain styled spans, so screen content, layout, colours,
scrolling, graph layout, and escaping can be tested without a real terminal.
Styles are semantic token names mapped to terminal colours by ``theme.py``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import metrics, theme, workflow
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
    "verifying": "blue",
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
    "verifying": "pill_blue",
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
        "verifying": "blue",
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


_SENSITIVE_TEXT = re.compile(
    r"(?:token|password|passwd|secret|api[_-]?key|authorization|密码|cookie"
    r"""|session(?:[_-]?id)?|\bsid)\s*['"]?\s*[:=]"""
    r"|bearer\s+|://[^/\s]+@|gh[pousr]_|github_pat_|-----BEGIN .*PRIVATE KEY",
    re.IGNORECASE,
)


def sanitize(value: object) -> str:
    text = "" if value is None else str(value)
    out: list[str] = []
    for char in text:
        code = ord(char)
        if code < 32 or code == 127 or 0x80 <= code <= 0x9F:
            out.append(" ")
        else:
            out.append(char)
    # Hide the whole field before wrapping or clipping can separate a key from its value.
    clean = "".join(out)
    return "已隐藏" if _SENSITIVE_TEXT.search(clean) else clean


def char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def display_width(text: str) -> int:
    return sum(char_width(char) for char in text)


def _parse_time(value: object) -> datetime | None:
    return metrics.parse_time(value)


def _resolve_now(now: object) -> datetime:
    moment = _parse_time(now)
    return moment if moment is not None else datetime.now(timezone.utc)


def _age_units(value: object, now: object) -> str | None:
    stamp = _parse_time(value)
    if stamp is None:
        return None
    seconds = max(0, int((_resolve_now(now) - stamp).total_seconds()))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def format_age(value: object, now: object = None) -> str:
    units = _age_units(value, now)
    return f"{units} ago" if units is not None else "unknown"


def format_elapsed(value: object, now: object = None) -> str:
    units = _age_units(value, now)
    return units if units is not None else "unknown"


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
    empty_style: str = "border",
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
        spans.append(Span("░" * (width - filled), empty_style))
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
    "verifying": ("◐", "blue"),
    "blocked": ("!", "yellow"),
    "failed": ("!", "red"),
    "unknown": ("!", "yellow"),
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
        item["attention"]
        for item in workspaces
        if isinstance(item, dict) and isinstance(item.get("attention"), dict)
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


def _error_lines() -> list[list[Span]]:
    return [
        [Span("Status error", "error")],
        [Span("Planning status unavailable.", "error")],
        [Span("Press r to retry or q to quit.", "muted")],
        [],
    ]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

SIDEBAR_GROUPS = metrics.SIDEBAR_GROUP_ORDER


def _sidebar_group(workspace: dict, now: object = None) -> str:
    return metrics.workspace_group(workspace, now)


def _implementation_tickets(workspace: dict) -> list[dict]:
    tickets = workspace.get("tickets")
    if not isinstance(tickets, list):
        return []
    return [item for item in tickets if isinstance(item, dict) and item.get("id")]


def _retrying_tickets(workspace: dict) -> list[tuple[str, int | None]]:
    tickets: list[tuple[str, int | None]] = []
    for entry in metrics.execution_tickets(workspace, "retrying"):
        raw_id = entry.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            continue
        attempts = entry.get("attempts")
        if (
            isinstance(attempts, int)
            and not isinstance(attempts, bool)
            and attempts >= 0
        ):
            attempt_count: int | None = attempts
        else:
            attempt_count = None
        tickets.append((sanitize(raw_id.strip()), attempt_count))
    return tickets


def _sidebar_row_style(workspace: dict, now: object = None) -> str:
    group = metrics.workspace_group(workspace, now)
    if group in ("Invalid", "Needs attention"):
        return "red"
    if group == "Awaiting approval":
        return "yellow"
    if group == "Done":
        return "green"
    return "plain"


def _sidebar_row_lines(
    workspace: dict, selected: bool, width: int, now: object = None
) -> list[list[Span]]:
    width = max(1, int(width))
    slug = sanitize(workspace.get("slug") or "")
    label = metrics.workspace_activity_label(workspace, now)
    percent = f"{metrics.display_percent(workspace)}%"
    row_style = "selected" if selected else _sidebar_row_style(workspace, now)
    bar = Span("▌ ", "selected") if selected else Span("  ")
    first_spans: list[Span] = [
        bar,
        Span("● ", row_style),
        Span(slug, row_style),
    ]
    if selected:
        used = sum(display_width(span.text) for span in first_spans)
        if used < width:
            first_spans.append(Span(" " * (width - used), "selected"))
    first = clip_spans(first_spans, width)

    label_text = truncate_text(label, 11)
    label_pad = max(0, 11 - display_width(label_text))
    second_text = f"{label_text}{' ' * label_pad}{percent:>4}"
    line_style = "selected" if selected else "muted"
    second_spans: list[Span] = [
        bar,
        Span("  ", "selected" if selected else "plain"),
        Span(second_text, line_style),
    ]
    if selected:
        used = sum(display_width(span.text) for span in second_spans)
        if used < width:
            second_spans.append(Span(" " * (width - used), "selected"))
    second = clip_spans(second_spans, width)
    return [first, second]


def _sidebar_window(
    header: list[list[Span]],
    list_lines: list[list[Span]],
    selected_indices: list[int],
    width: int,
    capacity: int,
) -> list[list[Span]]:
    if capacity <= len(header):
        return header[:capacity]
    available = capacity - len(header)
    total = len(list_lines)
    if available >= total:
        visible = list(list_lines)
        while len(visible) < available:
            visible.append(clip_spans([], width))
        return header + visible
    if available == 1:
        if selected_indices:
            return header + [list_lines[min(selected_indices[0], total - 1)]]
        return header + list_lines[:1]
    if available == 2:
        if selected_indices:
            start = max(0, min(min(selected_indices), total - 2))
        else:
            start = 0
        return header + list_lines[start : start + 2]

    content_cap = available - 2 if available >= 4 else available - 1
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
    top_hidden = start_row > 0
    bottom_hidden = start_row + len(window) < total
    visible: list[list[Span]] = []
    if available >= 4:
        if top_hidden:
            visible.append(clip_spans([Span("▲ more", "muted")], width))
        visible.extend(window)
        if bottom_hidden:
            visible.append(clip_spans([Span("▼ more", "muted")], width))
    else:
        if top_hidden and bottom_hidden:
            visible.append(clip_spans([Span("▲▼ more", "muted")], width))
        elif top_hidden:
            visible.append(clip_spans([Span("▲ more", "muted")], width))
        elif bottom_hidden:
            visible.append(clip_spans([Span("▼ more", "muted")], width))
        visible.extend(window)
    while len(visible) < available:
        visible.append(clip_spans([], width))
    return header + visible[:available]


def sidebar_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    width: int = 28,
    height: int | None = None,
    now: object = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    moment = _resolve_now(now)
    data = data if isinstance(data, dict) else {}
    workspaces = metrics.sidebar_workspaces(data, moment)
    header = [
        clip_spans([Span("  "), Span("WORKSPACES", "accent")], width),
        clip_spans([Span("  "), Span(f"{len(workspaces)} workspaces", "muted")], width),
        clip_spans([], width),
    ]

    grouped: dict[str, list[dict]] = {name: [] for name in SIDEBAR_GROUPS}
    for workspace in workspaces:
        grouped[_sidebar_group(workspace, moment)].append(workspace)

    list_lines: list[list[Span]] = []
    selected_indices: list[int] = []
    if not workspaces:
        list_lines.append(clip_spans([Span("  "), Span("(none)", "muted")], width))
    for label in SIDEBAR_GROUPS:
        items = grouped[label]
        if not items:
            continue
        style = {
            "Invalid": "red",
            "Needs attention": "yellow",
            "Awaiting approval": "yellow",
        }.get(label, "muted")
        list_lines.append(
            clip_spans([Span("  "), Span(label.upper(), style)], width)
        )
        for workspace in items:
            raw_slug = workspace.get("slug")
            selected = isinstance(raw_slug, str) and raw_slug == selected_slug
            start = len(list_lines)
            rows = _sidebar_row_lines(workspace, selected, width, moment)
            list_lines.extend(rows)
            if selected:
                selected_indices.extend([start, start + 1])

    if height is None:
        return header + list_lines
    return _sidebar_window(
        header, list_lines, selected_indices, width, max(0, int(height))
    )


# ---------------------------------------------------------------------------
# Top chrome: header, KPI strip, footer
# ---------------------------------------------------------------------------


def header_line(
    data: dict,
    project: Path | str,
    width: int | None = None,
    *,
    loaded_at: object = None,
    now: object = None,
) -> list[Span]:
    left: list[Span] = [
        Span(" "),
        Span("◆ ", "accent"),
        Span("sek", "accent"),
        Span("   "),
        Span(sanitize(project), "bold"),
    ]
    right: list[Span] = [
        Span(f"● live   updated {format_age(loaded_at, now)}", "muted"),
        Span(" "),
    ]
    if width is None:
        return left + [Span("   ")] + right
    left_width = sum(display_width(span.text) for span in left)
    right_width = sum(display_width(span.text) for span in right)
    gap = int(width) - left_width - right_width
    if gap >= 1:
        return left + [Span(" " * gap)] + right
    return left


MAIN_AREAS = ("portfolio", "run", "plan", "timeline", "agents")
AREA_TITLES = {
    "portfolio": "Portfolio",
    "run": "Run",
    "plan": "Plan",
    "timeline": "Timeline",
    "agents": "Agents",
    "flow": "Flow",
}
AREA_TOKENS = {
    "portfolio": "area_workspaces",
    "run": "area_board",
    "plan": "area_workspaces",
    "timeline": "area_timeline",
    "agents": "area_board",
    "flow": "area_flow",
}


def _kpi_blocks(data: dict, now: object = None) -> list[list[Span]]:
    summary = _summary(data)
    overall = metrics.overall_percent(data)
    counts = metrics.execution_counts(data)
    failed_blocked = counts["failed"] + counts["blocked"]
    blocked_style = "red" if failed_blocked else "muted"
    return [
        [Span("Progress", "muted"), Span("  "), Span(f"{overall}%", "accent")],
        [
            Span("Developing", "plain"),
            Span("  "),
            Span(str(counts["developing"]), "plain"),
        ],
        [
            Span("Verifying", "plain"),
            Span("  "),
            Span(str(counts["verifying"]), "plain"),
        ],
        [
            Span("Blocked", blocked_style),
            Span("  "),
            Span(str(failed_blocked), blocked_style),
        ],
        [Span("Features", "plain"), Span("  "), Span(str(summary["features"]), "plain")],
        [Span("Tickets", "plain"), Span("  "), Span(str(summary["tickets"]), "plain")],
    ]


def kpi_lines(
    data: dict, width: int, *, now: object = None
) -> list[list[Span]]:
    width = max(1, int(width))
    blocks = _kpi_blocks(data, now)
    gap = "   "
    gap_width = display_width(gap)
    while len(blocks) > 1:
        total = sum(
            sum(display_width(span.text) for span in block) for block in blocks
        )
        total += gap_width * (len(blocks) - 1)
        if total <= width:
            break
        blocks.pop()
    line: list[Span] = []
    for index, block in enumerate(blocks):
        if index:
            line.append(Span(gap))
        line.extend(block)
    return [clip_spans(line, width)]


FOOTER_HINTS = {
    "portfolio": "Portfolio · j/k workspace · g flow · Tab/1-5 view · ? help · q quit",
    "run": "Run · h/l lane · j/k card · Enter plan · g flow · Tab/1-5 · ? help · q quit",
    "plan": "Plan · j/k workspace · g flow · Tab/1-5 view · ? help · q quit",
    "agents": "Agents · j/k select · Enter details · b link · r refresh · q quit",
    "timeline": "Timeline · j/k workspace · Enter plan · g flow · Tab/1-5 · ? help · q quit",
    "flow": "Flow · j/k workspace · g back · Tab/1-5 · ? help · q quit",
}


DASHBOARD_HINTS = (
    ("↑↓ workspace", "workspace"),
    ("Tab focus", None),
    ("j/k ticket", "tickets"),
    ("PgUp/PgDn scroll", None),
    ("? help", None),
    ("q quit", None),
)


def footer_line(
    area: str = "portfolio",
    *,
    filter_text: str = "",
    notice: str = "",
    focus: str = "workspace",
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
    if area == "dashboard":
        for index, (label, owner) in enumerate(DASHBOARD_HINTS):
            if index:
                spans.append(Span("   "))
            style = "accent" if owner == focus else "muted"
            spans.append(Span(label, style))
    else:
        spans.append(Span(FOOTER_HINTS.get(area, FOOTER_HINTS["portfolio"]), "muted"))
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
        lines.extend(_error_lines())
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
# Portfolio
# ---------------------------------------------------------------------------

PORTFOLIO_WIDE_MIN = 120
PORTFOLIO_STATUS_COL = 14
PORTFOLIO_STAGES_COL = 13
PORTFOLIO_PROGRESS_COL = 9
PORTFOLIO_CURRENT_COL = 24
PORTFOLIO_NEXT_COL = 7
PORTFOLIO_ATTENTION_COL = 18
PORTFOLIO_AGE_COL = 13
PORTFOLIO_GAP = 2
PORTFOLIO_FIXED = (
    PORTFOLIO_STATUS_COL
    + PORTFOLIO_STAGES_COL
    + PORTFOLIO_PROGRESS_COL
    + PORTFOLIO_CURRENT_COL
    + PORTFOLIO_NEXT_COL
    + PORTFOLIO_ATTENTION_COL
    + PORTFOLIO_AGE_COL
    + PORTFOLIO_GAP * 7
)


def _spans_width(spans: list[Span]) -> int:
    return sum(display_width(span.text) for span in spans)


def _truncate_spans(spans: list[Span], width: int) -> list[Span]:
    if width <= 0:
        return []
    result: list[Span] = []
    used = 0
    for span in spans:
        text = sanitize(span.text)
        remaining = width - used
        if remaining <= 0:
            break
        span_width = display_width(text)
        if span_width <= remaining:
            result.append(Span(text, span.style))
            used += span_width
            continue
        head = truncate_text(text, remaining)
        if head:
            result.append(Span(head, span.style))
        break
    return result


def _pack_fields(
    fields: list[list[Span]], width: int, separator: str = "  "
) -> list[list[Span]]:
    width = max(1, int(width))
    sep_width = display_width(separator)
    lines: list[list[Span]] = []
    current: list[Span] = []
    for field in fields:
        parts = [span for span in field if span.text]
        if not parts:
            continue
        if _spans_width(parts) > width:
            parts = _truncate_spans(parts, width)
        field_width = _spans_width(parts)
        current_width = _spans_width(current)
        if current and current_width + sep_width + field_width > width:
            lines.append(current)
            current = []
            current_width = 0
        if current:
            current.append(Span(separator))
        current.extend(parts)
    if current:
        lines.append(current)
    return lines


def _ticket_record(workspace: dict, ticket_id: str) -> dict | None:
    tickets = workspace.get("tickets")
    if not isinstance(tickets, list):
        return None
    for ticket in tickets:
        if isinstance(ticket, dict) and ticket.get("id") == ticket_id:
            return ticket
    return None


def _portfolio_progress_spans(workspace: dict) -> list[Span]:
    progress = metrics.implementation_progress(workspace)
    if progress is not None:
        verified, total = progress
        implementation = workspace.get("implementation")
        status = implementation.get("status") if isinstance(implementation, dict) else ""
        return [Span(f"{verified}/{total}", implementation_style(status))]
    completed, total = metrics.stage_counts(workspace)
    return [Span(f"{completed}/{total}", "muted")]


def _portfolio_current_spans(workspace: dict, now: object) -> list[Span] | None:
    verifying = metrics.execution_tickets(workspace, "verifying")
    developing = metrics.execution_tickets(workspace, "developing")
    if verifying:
        key = "verifying"
        entry: dict = verifying[0]
    elif developing:
        key = "developing"
        entry = developing[0]
    else:
        entry = {}
        key = ""
        if metrics.uses_implementation(workspace):
            for phase, phase_key in (
                ("verifying", "verifying"),
                ("in-progress", "developing"),
            ):
                for ticket in _implementation_tickets(workspace):
                    if metrics.ticket_phase(ticket, workspace) != phase:
                        continue
                    entry = {
                        "id": ticket.get("id"),
                        "phase": phase,
                        "started_at": ticket.get("implementation_started_at"),
                        "verification_started_at": ticket.get(
                            "implementation_verification_started_at"
                        ),
                        "updated_at": ticket.get("implementation_updated_at"),
                    }
                    key = phase_key
                    break
                if entry:
                    break
        if not entry:
            return None
    ticket_id = sanitize(entry.get("id") or "")
    if not ticket_id:
        return None
    phase = sanitize(
        entry.get("phase") or ("verifying" if key == "verifying" else "in-progress")
    )
    record = _ticket_record(workspace, str(entry.get("id") or "")) or {}
    if key == "verifying":
        candidates = (
            entry.get("verification_started_at"),
            record.get("implementation_verification_started_at"),
        )
    else:
        candidates = (
            entry.get("started_at"),
            record.get("implementation_started_at"),
        )
    stamp = next(
        (value for value in candidates if _parse_time(value) is not None),
        None,
    )
    elapsed = format_elapsed(stamp, now)
    return [
        Span(ticket_id, "bold"),
        Span(" "),
        Span(phase, implementation_style(phase)),
        Span(" "),
        Span(elapsed, "muted"),
    ]


def _retrying_attention(workspace: dict) -> tuple[str, str] | None:
    tickets = _retrying_tickets(workspace)
    if not tickets:
        return None
    labels = [
        f"{ticket_id} (attempts {attempts})" if attempts is not None else ticket_id
        for ticket_id, attempts in tickets
    ]
    return f"retry {', '.join(labels)}", "yellow"


def _attention_info(workspace: dict) -> tuple[str, str] | None:
    attention = workspace.get("attention")
    if isinstance(attention, dict):
        kind = sanitize(attention.get("kind") or "attention")
        message = sanitize(attention.get("message") or "")
        style = "yellow" if attention.get("kind") == "approval" else "red"
        text = message or kind
        retrying = _retrying_attention(workspace)
        if retrying is not None:
            text = f"{text}; {retrying[0]}"
        return text, style
    retrying = _retrying_attention(workspace)
    if metrics.uses_implementation(workspace):
        implementation = workspace.get("implementation")
        if isinstance(implementation, dict):
            raw_problems = implementation.get("problems")
            if not isinstance(raw_problems, list):
                raw_problems = []
            problems = [
                sanitize(problem)
                for problem in raw_problems
                if isinstance(problem, str) and problem
            ]
            if problems:
                return problems[0], "yellow"
        for key in ("failed", "blocked"):
            entries = metrics.execution_tickets(workspace, key)
            if entries:
                ticket_id = sanitize(entries[0].get("id") or "")
                if ticket_id:
                    return f"{ticket_id} {key}", ("red" if key == "failed" else "yellow")
        raw_tickets = workspace.get("tickets")
        if not isinstance(raw_tickets, list):
            raw_tickets = []
        for ticket in raw_tickets:
            if not isinstance(ticket, dict):
                continue
            phase = metrics.ticket_phase(ticket, workspace)
            if phase in ("failed", "blocked"):
                ticket_id = sanitize(ticket.get("id") or "")
                if ticket_id:
                    return f"{ticket_id} {phase}", ("red" if phase == "failed" else "yellow")
        if retrying is not None:
            return retrying
        if metrics.awaiting_confirmation(workspace):
            return "awaiting confirmation", "yellow"
        return None
    return retrying


def _portfolio_row_wide(
    workspace: dict, selected: bool, width: int, now: object
) -> list[Span]:
    name_w = max(8, width - PORTFOLIO_FIXED)
    gap = Span(" " * PORTFOLIO_GAP)
    slug = sanitize(workspace.get("slug") or "")
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    status = str(workspace.get("status") or "unknown")
    raw_stages = workspace.get("stages")
    if not isinstance(raw_stages, list):
        raw_stages = []
    stages = [item for item in raw_stages if isinstance(item, dict)]
    row: list[Span] = [
        *_name_spans(slug, title, name_w),
        gap,
        *clip_spans(pill_spans(status, status), PORTFOLIO_STATUS_COL),
        gap,
    ]
    if stages:
        row.extend(clip_spans(stage_rail_spans(stages), PORTFOLIO_STAGES_COL))
    else:
        row.append(
            _field(
                workspace.get("current_stage") or "-",
                PORTFOLIO_STAGES_COL,
                "muted",
            )
        )
    row.extend(
        [
            gap,
            *clip_spans(_portfolio_progress_spans(workspace), PORTFOLIO_PROGRESS_COL),
            gap,
        ]
    )
    current = _portfolio_current_spans(workspace, now)
    if current:
        row.extend(clip_spans(current, PORTFOLIO_CURRENT_COL))
    else:
        row.append(_field("-", PORTFOLIO_CURRENT_COL, "muted"))
    row.append(gap)
    next_id = metrics.next_ready_ticket(workspace)
    row.append(
        _field(
            next_id or "-",
            PORTFOLIO_NEXT_COL,
            "bold" if next_id else "muted",
        )
    )
    row.append(gap)
    attention = _attention_info(workspace)
    if attention is not None:
        row.extend(
            clip_spans(
                [
                    Span(
                        truncate_text(attention[0], PORTFOLIO_ATTENTION_COL),
                        attention[1],
                    )
                ],
                PORTFOLIO_ATTENTION_COL,
            )
        )
    else:
        row.append(_field("-", PORTFOLIO_ATTENTION_COL, "muted"))
    row.append(gap)
    age_spans = [Span(format_age(workspace.get("updated_at"), now), "muted")]
    if metrics.workspace_stale(workspace, now):
        age_spans.extend([Span(" ", "plain"), Span("stale", "red")])
    row.extend(clip_spans(age_spans, PORTFOLIO_AGE_COL))
    return _selected(row, selected, width)


def _portfolio_wide_attention_detail(
    workspace: dict, selected: bool, width: int
) -> list[list[Span]]:
    attention = workspace.get("attention")
    if not isinstance(attention, dict):
        return []
    if _retrying_attention(workspace) is None:
        return []
    info = _attention_info(workspace)
    if info is None:
        return []
    text, style = info
    wrapped = wrap_display(text, max(1, width - 2), max_lines=2)
    return [
        _selected(
            [Span("! " if index == 0 else "  ", style), Span(part, style)],
            selected,
            width,
        )
        for index, part in enumerate(wrapped)
    ]


def _portfolio_row_narrow(
    workspace: dict, selected: bool, width: int, now: object
) -> list[list[Span]]:
    slug = sanitize(workspace.get("slug") or "")
    title = sanitize(workspace.get("title") or workspace.get("requirement") or "")
    status = str(workspace.get("status") or "unknown")
    identity: list[Span] = [Span(slug, "bold")]
    if title:
        identity.extend([Span("  "), Span(title)])
    stale = metrics.workspace_stale(workspace, now)
    first_fields: list[list[Span]] = [
        identity,
        pill_spans(status, status),
        [
            Span("updated ", "muted"),
            Span(format_age(workspace.get("updated_at"), now), "muted"),
        ],
    ]
    if stale:
        first_fields.append([Span("! stale", "red")])
    lines = [
        _selected(line, selected, width)
        for line in _pack_fields(first_fields, width)
    ]

    second_fields: list[list[Span]] = []
    raw_stages = workspace.get("stages")
    if not isinstance(raw_stages, list):
        raw_stages = []
    stages = [item for item in raw_stages if isinstance(item, dict)]
    if stages:
        second_fields.append(stage_rail_spans(stages))
    else:
        current_stage = sanitize(workspace.get("current_stage") or "")
        if current_stage:
            second_fields.append(
                [Span("stage ", "muted"), Span(current_stage, "bold")]
            )
    progress = _portfolio_progress_spans(workspace)
    if metrics.uses_implementation(workspace):
        second_fields.append([Span("impl ", "muted"), *progress])
    else:
        second_fields.append([Span("progress ", "muted"), *progress])
    current = _portfolio_current_spans(workspace, now)
    if current:
        second_fields.append([Span("current ", "muted"), *current])
    next_id = metrics.next_ready_ticket(workspace)
    if next_id:
        second_fields.append(
            [Span("next ", "muted"), Span(sanitize(next_id), "bold")]
        )
    if second_fields:
        lines.extend(
            _selected(line, selected, width)
            for line in _pack_fields(second_fields, width)
        )

    attention = _attention_info(workspace)
    if attention is not None:
        text, style = attention
        wrapped = wrap_display(text, max(1, width - 2), max_lines=2)
        for index, part in enumerate(wrapped):
            prefix = "! " if index == 0 else "  "
            lines.append(
                _selected([Span(prefix, style), Span(part, style)], selected, width)
            )
    return lines


def portfolio_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
    now: object = None,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    width = max(1, int(width))
    moment = _resolve_now(now)
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
    entries = metrics.sidebar_workspaces(data, moment)
    if not entries:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return [clip_spans(line, width) for line in lines]

    lines.append(section_rule(f"Portfolio · {len(entries)} workspaces", width))
    lines.append([])
    wide = width >= PORTFOLIO_WIDE_MIN
    if wide:
        name_w = max(8, width - PORTFOLIO_FIXED)
        gap = Span(" " * PORTFOLIO_GAP)
        header = [
            _field("Workspace / Title", name_w, "muted"),
            gap,
            _field("Status", PORTFOLIO_STATUS_COL, "muted"),
            gap,
            _field("Stages", PORTFOLIO_STAGES_COL, "muted"),
            gap,
            _field("Progress", PORTFOLIO_PROGRESS_COL, "muted"),
            gap,
            _field("Current", PORTFOLIO_CURRENT_COL, "muted"),
            gap,
            _field("Next", PORTFOLIO_NEXT_COL, "muted"),
            gap,
            _field("Attention", PORTFOLIO_ATTENTION_COL, "muted"),
            gap,
            _field("Age", PORTFOLIO_AGE_COL, "muted"),
        ]
        lines.append(clip_spans(header, width))
    else:
        lines.append(
            clip_spans(
                [
                    Span(
                        "Workspace · Status · Stages · Progress · Current · "
                        "Next · Attention · Age",
                        "muted",
                    )
                ],
                width,
            )
        )

    for label in metrics.PRIORITY_GROUP_ORDER:
        items = [
            item
            for item in entries
            if metrics.workspace_group(item, moment) == label
        ]
        if not items:
            continue
        lines.append([Span(f"{label}  {len(items)}", "muted")])
        for workspace in items:
            selected = workspace.get("slug") == selected_slug
            if wide:
                lines.append(
                    _portfolio_row_wide(workspace, selected, width, moment)
                )
                lines.extend(
                    _portfolio_wide_attention_detail(workspace, selected, width)
                )
            else:
                lines.extend(
                    _portfolio_row_narrow(workspace, selected, width, moment)
                )
    return [clip_spans(line, width) for line in lines]


# ---------------------------------------------------------------------------
# Workspace detail
# ---------------------------------------------------------------------------


def _ticket_lines(ticket: dict, workspace: dict, max_width: int) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    phase = metrics.ticket_phase(ticket, workspace)
    glyph, glyph_style = stage_glyph(phase)
    acceptance = ticket.get("acceptance") if isinstance(ticket.get("acceptance"), dict) else {}
    checked = acceptance.get("checked")
    total = acceptance.get("total")
    has_acceptance = _is_int(checked) and _is_int(total) and total > 0
    indent = "    "
    prefix_width = display_width(indent) + 2 + display_width(ticket_id) + 2
    tail_spans: list[Span] = []
    if metrics.uses_implementation(workspace):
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
            tail_spans.append(Span("  plan ", "muted"))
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
        if summary.get("confirmation") == "unknown":
            confirm, confirm_style = "unknown", "gray"
        elif impl_status == "completed":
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


def _delivery_spans(implementation: dict) -> list[Span]:
    integration = sanitize(implementation["integration"])
    report = sanitize(implementation.get("confirmation") or "unknown")
    failed = integration == "failed"
    if report == "awaiting":
        report = "awaiting confirmation"
    return [
        Span(("! " if failed else "") + f"Integration {integration}", "red" if failed else "bold"),
        Span(f"   Report {report}", "muted"),
    ]


def detail_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
    include_header: bool = True,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())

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
    if include_header:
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
            if "integration" in implementation:
                lines.append(clip_spans(row, width))
                row = _delivery_spans(implementation)
            elif implementation.get("awaiting_confirmation") is True:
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


FLOW_ROLE_STYLES = {
    "now": "blue",
    "verifying": "blue",
    "next": "green",
    "ready": "green",
    "waiting": "yellow",
    "retry": "yellow",
    "verified": "green",
    "failed": "red",
    "blocked": "yellow",
    "pending": "gray",
}


def _flow_role_span(role: str | None) -> list[Span]:
    if not role:
        return []
    return [
        Span("  "),
        Span(
            sanitize(role),
            FLOW_ROLE_STYLES.get(role, "muted"),
        ),
    ]


def _graph_box(
    ticket: dict,
    workspace: dict | None,
    box_width: int,
    role: str | None = None,
) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(metrics.ticket_phase(ticket, workspace))
    inner = max(4, box_width - 4)
    title_row: list[Span] = [Span(truncate_text(title, inner))] if title else [Span("(untitled)", "muted")]
    status_row: list[Span] = [*pill_spans(status, status)]
    commit = ticket.get("implementation_commit")
    commit_text = isinstance(commit, str) and bool(commit)
    if role:
        status_row.extend(_flow_role_span(role))
        body = [title_row, status_row]
        if commit_text:
            body.append(
                [
                    Span("commit ", "muted"),
                    Span(sanitize(commit)[:8], "muted"),
                ]
            )
    else:
        if commit_text:
            status_row.extend(
                [
                    Span("  commit ", "muted"),
                    Span(sanitize(commit)[:8], "muted"),
                ]
            )
        body = [title_row, status_row]
    return panel_lines(
        [Span(ticket_id, "bold")],
        body,
        box_width,
        border_style="border",
        title_style="bold",
    )


def _graph_wide_lines(
    layout: GraphLayout, workspace: dict | None = None, width: int = 80
) -> list[list[Span]]:
    width = max(1, int(width))
    lines: list[list[Span]] = []
    if layout.cycle_nodes:
        lines.append(
            [
                Span("Cycle detected among: ", "red"),
                Span(", ".join(sanitize(item) for item in layout.cycle_nodes), "red"),
            ]
        )
    roles = metrics.flow_roles(workspace) if isinstance(workspace, dict) else None
    outgoing: dict[str, list[str]] = {}
    for source, target in layout.edges:
        outgoing.setdefault(source, []).append(target)
    gap = 2
    min_box = 26
    columns = max(1, min(3, (width + gap) // (min_box + gap)))
    box_width = max(min_box, (width - gap * (columns - 1)) // columns)
    for level_index, nodes in enumerate(layout.levels):
        if level_index:
            lines.append([])
        lines.append(
            [
                Span(f"Level {level_index}", "accent"),
                Span(f"   {len(nodes)} tickets", "muted"),
            ]
        )
        for start in range(0, len(nodes), columns):
            chunk = nodes[start : start + columns]
            boxes = [
                _graph_box(
                    ticket,
                    workspace,
                    box_width,
                    roles.get(str(ticket.get("id"))) if roles is not None else None,
                )
                for ticket in chunk
            ]
            height = max(len(box) for box in boxes)
            for row in range(height):
                line: list[Span] = []
                for index, box in enumerate(boxes):
                    if index:
                        line.append(Span(" " * gap))
                    cell = box[row] if row < len(box) else clip_spans([], box_width)
                    line.extend(clip_spans(cell, box_width))
                lines.append(clip_spans(line, width))
        for ticket in nodes:
            ticket_id = sanitize(ticket.get("id") or "")
            for target in outgoing.get(str(ticket.get("id")), []):
                lines.append(
                    [
                        Span(f"  {ticket_id} ", "muted"),
                        Span("──▶ ", "accent"),
                        Span(sanitize(target), "muted"),
                    ]
                )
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
    roles = metrics.flow_roles(workspace) if isinstance(workspace, dict) else None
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
            raw_id = str(ticket.get("id") or "")
            ticket_id = sanitize(raw_id)
            title = sanitize(ticket.get("title") or "")
            status = sanitize(metrics.ticket_phase(ticket, workspace))
            role = roles.get(raw_id) if roles is not None else None
            spans = [
                Span("  ▸ ", "accent"),
                Span(ticket_id, "bold"),
                *_flow_role_span(role),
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
    include_heading: bool = True,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    workspace = _workspace(data, selected_slug)
    if not workspaces:
        if not error:
            lines.append([Span("No planning workspaces in this project.", "muted")])
        return lines
    if workspace is None:
        lines.append([Span("Select a workspace.", "muted")])
        return lines

    if include_heading:
        lines.append(_graph_header(workspace, include_title=include_title))
        lines.append([])
    tickets = workspace.get("tickets") if isinstance(workspace.get("tickets"), list) else []
    if not tickets:
        lines.append([Span("No tickets in this workspace.", "muted")])
        return lines
    layout = build_graph(workspace)
    if width < 60:
        lines.extend(_graph_narrow_lines(layout, workspace))
    else:
        lines.extend(_graph_wide_lines(layout, workspace, width=width))
    return lines


# ---------------------------------------------------------------------------
# Run (execution lanes)
# ---------------------------------------------------------------------------

RUN_WIDE_MIN = 136

RUN_MARKERS = {
    "in-progress": ("◐", "in-progress", "blue"),
    "verifying": ("◐", "verifying", "blue"),
    "unknown": ("!", "unknown", "yellow"),
    "next": ("▶", "next", "accent"),
    "ready": ("○", "ready", "green"),
    "waiting": ("…", "waiting", "yellow"),
    "retry": ("↻", "retry", "yellow"),
    "failed": ("✗", "failed", "red"),
    "blocked": ("!", "blocked", "yellow"),
    "verified": ("✓", "verified", "green"),
    "done": ("✓", "done", "green"),
    "pending": ("○", "pending", "gray"),
}


def _run_marker(card: dict) -> list[Span]:
    role = str(card.get("role") or "pending")
    glyph, label, style = RUN_MARKERS.get(role, ("○", role, "muted"))
    return [Span(f"{glyph} {label}", style)]


def _run_card_lines(
    card: dict,
    col_w: int,
    selected: bool = False,
    *,
    now: object = None,
) -> list[list[Span]]:
    ticket_id = sanitize(card.get("id") or "")
    title = card.get("title") or ""
    role = str(card.get("role") or "pending")
    lane = str(card.get("lane") or "ready")
    attempts = card.get("attempts")
    commit = card.get("commit")
    content: list[list[Span]] = [[Span(ticket_id, "bold")]]
    content.append(_run_marker(card))
    if role == "waiting":
        waiting_on = [
            sanitize(item)
            for item in card.get("waiting_on") or []
            if isinstance(item, str) and item
        ]
        if waiting_on:
            for line in wrap_display(
                "waiting on " + ", ".join(waiting_on), max(1, col_w), max_lines=2
            ):
                content.append([Span(line, "yellow")])
    for line in wrap_display(title, max(1, col_w), max_lines=2):
        content.append([Span(line)])
    if role != "retry":
        if lane in ("in-progress", "verifying"):
            key = "started_at" if lane == "in-progress" else "verification_started_at"
            raw = card.get(key)
            started = _parse_time(raw)
            if started is not None:
                content.append([Span(f"start {started:%H:%M}", "muted")])
                content.append([Span(f"elapsed {format_elapsed(started, now)}", "muted")])
        elif lane in ("verified", "failed"):
            started = _parse_time(card.get("started_at"))
            if started is not None:
                content.append([Span(f"start {started:%H:%M}", "muted")])
                finished = _parse_time(card.get("finished_at"))
                if finished is not None:
                    content.append(
                        [
                            Span(
                                f"elapsed {format_elapsed(started, finished)}",
                                "muted",
                            )
                        ]
                    )
    if _is_int(attempts) and attempts > 0:
        content.append([Span(f"attempts {attempts}", "muted")])
    if isinstance(commit, str) and commit:
        content.append([Span(f"commit {sanitize(commit)[:8]}", "muted")])
    rows = [clip_spans(line, col_w) for line in content]
    if selected:
        rows = [
            [Span(span.text, "selected") for span in row]
            for row in rows
        ]
    return rows


def run_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 80,
    selection: tuple[int, int] | None = None,
    include_title: bool = True,
    include_heading: bool = True,
    now: object = None,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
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
        heading.extend([Span("Run", "title"), Span("  ·  ")])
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
    if include_heading:
        lines.append(heading)
    lanes = metrics.run_lanes(workspace)
    if not any(cards for _, _, cards in lanes):
        if include_heading:
            lines.append([])
        lines.append([Span("No tickets in this workspace.", "muted")])
        return lines
    if include_heading:
        lines.append([])

    def lane_parts(
        lane_key: str, label: str, cards: list[dict], lane_index: int, panel_w: int
    ) -> tuple[list[Span], list[list[Span]]]:
        inner = max(4, panel_w - 4)
        body: list[list[Span]] = []
        if not cards:
            body.append([Span("(none)", "muted")])
        for row_index, card in enumerate(cards):
            if body:
                body.append([])
            selected = selection == (lane_index, row_index)
            body.extend(_run_card_lines(card, inner, selected, now=now))
        title_spans: list[Span] = [
            Span(label, "accent"),
            Span(f" {len(cards)}", "muted"),
        ]
        return title_spans, body

    if width >= RUN_WIDE_MIN:
        gap = 2
        col_w = max(14, (width - gap * (len(lanes) - 1)) // len(lanes))
        parts = [
            lane_parts(lane_key, label, cards, index, col_w)
            for index, (lane_key, label, cards) in enumerate(lanes)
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
            lines.append(clip_spans(line, width))
        return lines

    for lane_index, (lane_key, label, cards) in enumerate(lanes):
        title_spans, body = lane_parts(lane_key, label, cards, lane_index, width)
        if lane_index:
            lines.append([])
        lines.extend(panel_lines(title_spans, body, width))
    return lines


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------

EMPTY_TIMELINE_MESSAGE = "No execution events recorded."
TIMELINE_TIME_FORMAT = "%m-%d %H:%M:%S"
EVENT_LABELS = {
    "workspace_start": "workspace start",
    "ticket_start": "ticket start",
    "verification_start": "verification start",
    "verification_pass": "verification pass",
    "verification_retry": "verification retry",
    "verification_failure": "verification failure",
    "ticket_block": "ticket blocked",
    "ticket_pending_reset": "ticket pending reset",
    "awaiting_confirmation": "awaiting confirmation",
    "report_confirmed": "confirmed report",
    "report_rejected": "rejected report",
    "workspace_resume": "workspace resume",
}
EVENT_STYLES = {
    "workspace_start": "blue",
    "ticket_start": "blue",
    "verification_start": "blue",
    "verification_pass": "green",
    "verification_retry": "yellow",
    "verification_failure": "red",
    "ticket_block": "yellow",
    "ticket_pending_reset": "muted",
    "awaiting_confirmation": "yellow",
    "report_confirmed": "green",
    "report_rejected": "red",
    "workspace_resume": "accent",
}


def _timeline_event_detail(event: dict) -> list[Span]:
    detail: list[Span] = []
    commit = event.get("commit")
    if isinstance(commit, str) and commit.strip():
        detail.append(Span(f"commit {sanitize(commit.strip())}", "muted"))
    note = event.get("note")
    if isinstance(note, str) and note.strip():
        if detail:
            detail.append(Span("  ", "divider"))
        detail.append(Span(f"note {sanitize(note.strip())}", "muted"))
    return detail


def _timeline_events(data: dict, now: object) -> list[dict]:
    # Iterate workspaces in shared display order, then events in their recorded
    # order; a stable sort by timestamp descending keeps that order on ties.
    rows: list[dict] = []
    for workspace in metrics.sidebar_workspaces(data, now):
        slug = workspace.get("slug")
        if not isinstance(slug, str) or not slug:
            continue
        execution = metrics.execution_summary(workspace)
        if execution is None:
            continue
        events = execution.get("events")
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            raw_type = event.get("type")
            if not isinstance(raw_type, str):
                continue
            event_type = raw_type.strip()
            label = EVENT_LABELS.get(event_type)
            if label is None:
                continue
            stamp = metrics.parse_time(event.get("timestamp"))
            if stamp is None:
                continue
            raw_ticket = event.get("ticket")
            ticket = (
                raw_ticket.strip()
                if isinstance(raw_ticket, str) and raw_ticket.strip()
                else None
            )
            rows.append(
                {
                    "timestamp": stamp,
                    "time": stamp.strftime(TIMELINE_TIME_FORMAT),
                    "workspace": slug,
                    "ticket": ticket,
                    "event_type": event_type,
                    "label": label,
                    "detail": _timeline_event_detail(event),
                }
            )
    rows.sort(key=lambda row: row["timestamp"], reverse=True)
    return rows


def _timeline_row_lines(
    row: dict, selected: bool, width: int
) -> list[list[Span]]:
    width = max(1, int(width))
    main: list[Span] = [
        Span(row["time"], "muted"),
        Span("  "),
        Span(sanitize(row["workspace"]), "bold"),
    ]
    if row["ticket"]:
        main.extend([Span("  "), Span(sanitize(row["ticket"]), "bold")])
    main.extend(
        [
            Span("  "),
            Span(
                row["label"],
                EVENT_STYLES.get(row["event_type"], "plain"),
            ),
        ]
    )
    detail = row["detail"]
    lines: list[list[Span]] = []
    if detail:
        if _spans_width(main) + 2 + _spans_width(detail) <= width:
            lines.append([*main, Span("  "), *detail])
        else:
            lines.append(_truncate_spans(main, width))
            lines.append(_truncate_spans([Span("  "), *detail], width))
    else:
        lines.append(_truncate_spans(main, width))
    return [_selected(line, selected, width) for line in lines]


def timeline_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    error: str | None = None,
    width: int = 100,
    include_title: bool = True,
    now: object = None,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    width = max(1, int(width))
    moment = _resolve_now(now)
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
    rows = _timeline_events(data, moment)
    if include_title:
        lines.append(
            [
                Span("◆ ", "grad2"),
                Span("Timeline", "title"),
                Span(f"  {len(rows)} events", "muted"),
            ]
        )
        lines.append([])
    if not rows:
        if not error:
            lines.append([Span(EMPTY_TIMELINE_MESSAGE, "muted")])
        return [clip_spans(line, width) for line in lines]
    for row in rows:
        selected = row["workspace"] == selected_slug
        lines.extend(_timeline_row_lines(row, selected, width))
    return [clip_spans(line, width) for line in lines]


# ---------------------------------------------------------------------------
# Help modal
# ---------------------------------------------------------------------------

HELP_SECTIONS = (
    (
        "Dashboard",
        (
            ("↑/↓ or j/k", "move workspace or ticket"),
            ("Tab", "switch focus between workspaces and tickets"),
            ("/", "filter workspaces"),
            (":", "command palette"),
            ("r", "refresh"),
            ("q", "quit"),
        ),
    ),
    (
        "Areas",
        (
            ("Tab / Shift-Tab", "next / previous view"),
            ("1-5", "show Portfolio, Run, Plan, Timeline, Agents"),
            ("Enter", "open Plan from Run or Timeline"),
            ("g", "toggle Flow view"),
        ),
    ),
    (
        "Navigate",
        (
            ("j/k", "move workspace or run card"),
            ("h/l", "move across run lanes"),
            ("PgUp/PgDn", "scroll the view"),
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
            (":dashboard", "switch to Dashboard"),
            (":portfolio", "switch to Portfolio"),
            (":run / :plan", "switch to Run or Plan"),
            ("b", "follow verified link between Workflow and Agents"),
            (":start", "start Codex after confirmation"),
            (":resume / :handoff", "use selected Agent"),
            (":stop RUN_ID", "request selected idle Agent exit"),
            (":cancel / :retry", "append handoff task ID"),
            (":continue / :delete", "append handoff task ID"),
            (":agents", "show local sessions (5)"),
            (":timeline", "switch to Timeline"),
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
# Dashboard (single-page workspace and ticket view)
# ---------------------------------------------------------------------------


def _divider_line(width: int) -> list[Span]:
    width = max(1, int(width))
    return clip_spans([Span("─" * width, "divider")], width)


def _ticket_status_style(ticket: dict, workspace: dict) -> str:
    label = metrics.ticket_status_label(ticket, workspace)
    return {
        "Developing": "blue",
        "In progress": "blue",
        "Pending": "muted",
        "Verifying": "yellow",
        "Verified": "green",
        "Done": "green",
        "Failed": "red",
        "Blocked": "yellow",
        "Unknown": "yellow",
    }.get(label, "muted")


FLOW_BOX_INNER = 12
FLOW_BOX_WIDTH = FLOW_BOX_INNER + 4
FLOW_ARROW = " ─▶"
FLOW_ARROW_WIDTH = len(FLOW_ARROW)


def _flow_box_style(status: str) -> tuple[str, str]:
    _, style = stage_glyph(status)
    if status == "in-progress":
        return "selected", "selected"
    if status == "pending":
        return "divider", "muted"
    return style, style


def _flow_box_lines(label: str, status: str) -> list[list[Span]]:
    glyph, _ = stage_glyph(status)
    border_style, content_style = _flow_box_style(status)
    wrapped = wrap_display(f"{glyph} {label}", FLOW_BOX_INNER, max_lines=4)
    lines: list[list[Span]] = [
        [Span("╭" + "─" * (FLOW_BOX_INNER + 2) + "╮", border_style)]
    ]
    for text_line in wrapped:
        pad = max(0, FLOW_BOX_INNER - display_width(text_line))
        lines.append(
            [
                Span("│", border_style),
                Span(" ", border_style),
                Span(text_line, content_style),
                Span(" " * pad, border_style),
                Span(" ", border_style),
                Span("│", border_style),
            ]
        )
    lines.append([Span("╰" + "─" * (FLOW_BOX_INNER + 2) + "╯", border_style)])
    return lines


def _flow_box_blank_line(status: str) -> list[Span]:
    border_style, _ = _flow_box_style(status)
    return [
        Span("│", border_style),
        Span(" " * (FLOW_BOX_INNER + 2), border_style),
        Span("│", border_style),
    ]


def _pack_flow_boxes(
    items: list[tuple[str, str]], width: int
) -> list[list[Span]]:
    width = max(1, int(width))
    if not items:
        return []
    per_row = max(
        1,
        (width + FLOW_ARROW_WIDTH) // (FLOW_BOX_WIDTH + FLOW_ARROW_WIDTH),
    )
    lines: list[list[Span]] = []
    for start in range(0, len(items), per_row):
        row = items[start : start + per_row]
        boxes = [
            (status, _flow_box_lines(label, status)) for label, status in row
        ]
        max_content = max(len(box_lines) - 2 for _, box_lines in boxes)
        padded: list[tuple[list[Span], list[list[Span]], list[Span]]] = []
        for status, box_lines in boxes:
            content = list(box_lines[1:-1])
            while len(content) < max_content:
                content.append(_flow_box_blank_line(status))
            padded.append((box_lines[0], content, box_lines[-1]))
        gap = " " * FLOW_ARROW_WIDTH
        top: list[Span] = []
        for index, (top_line, _, _) in enumerate(padded):
            if index:
                top.append(Span(gap))
            top.extend(top_line)
        lines.append(clip_spans(top, width))
        for content_index in range(max_content):
            middle: list[Span] = []
            for index, (_, content, _) in enumerate(padded):
                if index:
                    middle.append(Span(FLOW_ARROW, "border"))
                middle.extend(content[content_index])
            lines.append(clip_spans(middle, width))
        bottom: list[Span] = []
        for index, (_, _, bottom_line) in enumerate(padded):
            if index:
                bottom.append(Span(gap))
            bottom.extend(bottom_line)
        lines.append(clip_spans(bottom, width))
    return lines


def _flow_card_lines(
    stage_id: str,
    status: str,
    content_lines: list[list[Span]],
    width: int,
) -> list[list[Span]]:
    width = max(1, int(width))
    glyph, style = stage_glyph(status)
    border_style = "divider" if status == "pending" else style
    title = f"{glyph} {workflow.STAGE_LABELS[stage_id]}"
    title_width = display_width(title)
    remaining = max(0, width - 3 - title_width - 2)
    top = [
        Span("╭─ ", border_style),
        Span(title, style),
        Span(" ", border_style),
        Span("─" * remaining + "╮", border_style),
    ]
    lines = [clip_spans(top, width)]
    inner_width = max(1, width - 4)
    if not content_lines:
        content_lines = [[]]
    for row in content_lines:
        lines.append(
            clip_spans(
                [
                    Span("│", border_style),
                    Span(" "),
                    *clip_spans(row, inner_width),
                    Span(" "),
                    Span("│", border_style),
                ],
                width,
            )
        )
    lines.append(
        clip_spans(
            [Span("╰" + "─" * max(0, width - 2) + "╯", border_style)], width
        )
    )
    return lines


def _flow_connector_lines(width: int) -> list[list[Span]]:
    width = max(1, int(width))
    center = max(0, (width - 1) // 2)
    return [
        clip_spans([Span(" " * center + "│", "border")], width),
        clip_spans([Span(" " * max(0, center - 1) + "▼", "border")], width),
    ]


def _implement_chain_lines(
    rows: list[workflow.ImplementRow], width: int
) -> list[list[Span]]:
    width = max(1, int(width))
    if not rows:
        return _pack_flow_boxes([("No tickets", "pending")], width)
    id_width = max(6, max(display_width(row.ticket_id) for row in rows) + 2)
    inline = width >= id_width + 4 * FLOW_BOX_WIDTH + 3 * FLOW_ARROW_WIDTH
    lines: list[list[Span]] = []
    for row in rows:
        ticket_id = row.ticket_id
        items = [(step.label, step.status) for step in row.steps]
        indent = 0
        if not inline:
            lines.append(clip_spans([Span(ticket_id, "bold")], width))
            lines.extend(_pack_flow_boxes(items, width))
        else:
            indent = id_width
            boxes = [_flow_box_lines(label, status) for label, status in items]
            max_content = max(len(box_lines) - 2 for box_lines in boxes)
            padded: list[tuple[list[Span], list[list[Span]], list[Span]]] = []
            for (_, status), box_lines in zip(items, boxes):
                content = list(box_lines[1:-1])
                while len(content) < max_content:
                    content.append(_flow_box_blank_line(status))
                padded.append((box_lines[0], content, box_lines[-1]))
            top = [Span(" " * id_width)]
            for index, (top_line, _, _) in enumerate(padded):
                if index:
                    top.append(Span(" " * FLOW_ARROW_WIDTH))
                top.extend(top_line)
            lines.append(clip_spans(top, width))
            for content_index in range(max_content):
                row_line = [_field(ticket_id, id_width, "bold")]
                for index, (_, content, _) in enumerate(padded):
                    if index:
                        row_line.append(Span(FLOW_ARROW, "border"))
                    row_line.extend(content[content_index])
                lines.append(clip_spans(row_line, width))
            bottom = [Span(" " * id_width)]
            for index, (_, _, bottom_line) in enumerate(padded):
                if index:
                    bottom.append(Span(" " * FLOW_ARROW_WIDTH))
                bottom.extend(bottom_line)
            lines.append(clip_spans(bottom, width))
        info = (
            f"by {row.implemented_by or 'unknown'} · "
            f"verified by {row.verified_by or 'unknown'}"
        )
        for info_line in wrap_display(
            info, max(10, width - indent), max_lines=2
        ):
            lines.append(
                clip_spans(
                    [Span(" " * indent), Span(info_line, "muted")], width
                )
            )
    return lines


def _flow_stage_content(
    workspace: dict, stage_id: str, status: str, width: int
) -> list[list[Span]]:
    inner = max(1, int(width) - 4)
    if stage_id in ("requirement", "code-plan", "final-check"):
        flow = workflow.flow_for(workspace, stage_id)
        return _pack_flow_boxes(
            [(step.label, step.status) for step in flow.steps], inner
        )
    if stage_id == "specs":
        steps = workflow.feature_nodes(workspace)
        if not steps:
            steps = [workflow.Step("Write specs", status)]
        return _pack_flow_boxes(
            [(step.label, step.status) for step in steps], inner
        )
    if stage_id == "tickets":
        steps = workflow.ticket_nodes(workspace)
        if not steps:
            steps = [workflow.Step("Write tickets", status)]
        return _pack_flow_boxes(
            [(step.label, step.status) for step in steps], inner
        )
    if stage_id == "implement":
        return _implement_chain_lines(workflow.implement_rows(workspace), inner)
    results, final = workflow.verify_sections(workspace)
    lines: list[list[Span]] = []
    if results:
        lines.extend(
            _pack_flow_boxes(
                [(step.label, step.status) for step in results], inner
            )
        )
        parts = []
        for step in results:
            ticket_id = step.label.split(" ", 1)[0]
            parts.append(f"{ticket_id} {step.by or 'unknown'}")
        info = "verified by: " + " · ".join(parts)
        for info_line in wrap_display(info, inner, max_lines=3):
            lines.append([Span(info_line, "muted")])
    lines.extend(
        _pack_flow_boxes(
            [(step.label, step.status) for step in final], inner
        )
    )
    return lines


def _ticket_blocker_spans(
    ticket: dict, workspace: dict, tickets_by_id: dict[str, dict]
) -> list[Span]:
    raw_blockers = ticket.get("blocked_by")
    blockers = [
        str(item)
        for item in (raw_blockers if isinstance(raw_blockers, list) else [])
        if isinstance(item, str) and item
    ]
    if not blockers:
        return [Span("—", "muted")]
    spans: list[Span] = []
    for index, blocker_id in enumerate(blockers):
        if index:
            spans.append(Span("  "))
        blocker = tickets_by_id.get(blocker_id)
        if blocker is None:
            spans.append(Span(f"{sanitize(blocker_id)}  missing", "yellow"))
            continue
        phase = metrics.ticket_phase(blocker, workspace)
        done = phase in ("verified", "done", "completed")
        active = phase in ("in-progress", "verifying")
        style = "green" if done else ("blue" if active else "muted")
        glyph = "✓" if done else ("◐" if active else "○")
        spans.append(Span(f"{sanitize(blocker_id)}  {glyph} {phase}", style))
    return spans


def _dashboard_heading(
    left: list[Span], right: list[Span], width: int
) -> list[Span]:
    left_width = sum(display_width(span.text) for span in left)
    right_width = sum(display_width(span.text) for span in right)
    gap = width - left_width - right_width
    if gap >= 1:
        return left + [Span(" " * gap)] + right
    return left


def dashboard_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    selected_ticket: str | None = None,
    error: str | None = None,
    width: int = 100,
    now: object = None,
) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    width = max(1, int(width))
    moment = _resolve_now(now)
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    if not workspaces:
        if not error:
            lines.append(
                clip_spans(
                    [Span("No planning workspaces in this project.", "muted")], width
                )
            )
        return lines
    workspace = _workspace(data, selected_slug)
    if workspace is None:
        lines.append(clip_spans([Span("Select a workspace.", "muted")], width))
        return lines

    slug = sanitize(workspace.get("slug") or "")
    status = str(workspace.get("status") or "unknown")
    implementation = workspace.get("implementation")
    has_delivery = isinstance(implementation, dict) and "integration" in implementation
    status_label = sanitize(f"Planning {status}" if has_delivery else status)
    slug_width = max(8, width - display_width(status_label) - 5)
    lines.append(
        _dashboard_heading(
            [Span("◆ ", "bold"), Span(truncate_text(slug, slug_width), "bold")],
            [Span(f"● {status_label}", status_style(status))],
            width,
        )
    )

    if has_delivery:
        progress = [
            Span(f"{implementation['verified']}/{implementation['total']} verified", "bold"),
        ]
        delivery = _delivery_spans(implementation)
        if _spans_width(progress) + 3 + _spans_width(delivery) <= width:
            lines.append([*progress, Span("   "), *delivery])
        else:
            lines.extend([progress, delivery])

    percent = metrics.display_percent(workspace)
    lines.append(
        _dashboard_heading(
            [
                Span(f"{'Progress':<10}", "muted"),
                *progress_spans(
                    percent, 20, filled_style="accent", empty_style="accent"
                ),
                Span(" "),
                Span(f"{percent}%", "accent"),
            ],
            [Span("✓ done  ◐ active  ○ pending  ! failed", "muted")],
            width,
        )
    )

    statuses = workflow.stage_statuses(workspace)
    actors = workflow.stage_actors(workspace)
    links = [link for link in data.get("links", ()) if link["workspace"] == slug]
    if not links:
        lines.append(clip_spans([Span("Session links: unlinked (role labels only)", "muted")], width))
    for link in links:
        label = "{ticket} {role} / {state} / {session}".format(**link)
        lines.append(clip_spans([Span(sanitize(label), "accent")], width))
    inner_width = max(1, width - 4)
    for index, stage_id in enumerate(workflow.STAGES):
        status = statuses.get(stage_id, "pending")
        content = _flow_stage_content(workspace, stage_id, status, width)
        written, checked = actors.get(stage_id, ("", ""))
        actor_text = (
            f"written by {written or 'unknown'} · "
            f"checked by {checked or 'unknown'}"
        )
        actor_lines = [
            [Span(line, "muted")]
            for line in wrap_display(actor_text, inner_width, max_lines=2)
        ]
        lines.extend(
            _flow_card_lines(stage_id, status, actor_lines + content, width)
        )
        if index < len(workflow.STAGES) - 1:
            lines.extend(_flow_connector_lines(width))
    lines.append(_divider_line(width))

    tickets = metrics.workspace_tickets(workspace)
    progress = metrics.implementation_progress(workspace)
    if progress is None:
        counts = metrics.ticket_counts(workspace)
        done_count, total_count = counts["done"], counts["total"]
        done_word = "done"
    else:
        done_count, total_count = progress
        done_word = "verified"
    lines.append(
        _dashboard_heading(
            [Span("TICKETS", "accent")],
            [Span(f"{done_count} / {total_count} {done_word}", "muted")],
            width,
        )
    )

    if not tickets:
        lines.append(clip_spans([Span("(no tickets)", "muted")], width))
        return [clip_spans(line, width) for line in lines]

    labels = [
        (ticket, metrics.ticket_status_label(ticket, workspace)) for ticket in tickets
    ]
    id_w = max(
        8,
        min(
            12,
            max(display_width(sanitize(ticket.get("id") or "")) for ticket in tickets)
            + 2,
        ),
    )
    status_w = max(
        display_width("Status"),
        max(display_width(label) for _, label in labels),
    )
    status_col = max(id_w + 2 + 8, int(width * 62 // 100))
    status_col = min(status_col, max(id_w + 2, width - status_w))
    title_w = max(4, status_col - id_w - 2)

    lines.append(
        [
            _field("ID", id_w, "muted"),
            Span("  "),
            _field("Title", title_w, "muted"),
            Span("  "),
            _field("Status", status_w, "muted"),
        ]
    )
    lines.append(_divider_line(width))

    ticket_ids = [str(ticket.get("id") or "") for ticket in tickets]
    selected_id = (
        selected_ticket if selected_ticket in ticket_ids else ticket_ids[0]
    )
    for ticket, label in labels:
        ticket_id = sanitize(ticket.get("id") or "")
        title = sanitize(ticket.get("title") or "")
        if ticket_id == selected_id:
            row: list[Span] = [
                _field(ticket_id, id_w, "selected"),
                Span("  ", "selected"),
                _field(title, title_w, "selected_strong"),
                Span("  ", "selected"),
                _field(label, status_w, "selected"),
            ]
            used = sum(display_width(span.text) for span in row)
            if used < width:
                row.append(Span(" " * (width - used), "selected"))
            lines.append(clip_spans(row, width))
        else:
            lines.append(
                clip_spans(
                    [
                        _field(ticket_id, id_w, "muted"),
                        Span("  "),
                        _field(title, title_w, "plain"),
                        Span("  "),
                        _field(
                            label,
                            status_w,
                            _ticket_status_style(ticket, workspace),
                        ),
                    ],
                    width,
                )
            )
    lines.append(_divider_line(width))

    selected = next(
        ticket for ticket in tickets if str(ticket.get("id") or "") == selected_id
    )
    lines.extend(_selected_ticket_details(selected, workspace, tickets, width))
    return [clip_spans(line, width) for line in lines]


def _selected_ticket_details(
    selected: dict, workspace: dict, tickets: list[dict], width: int
) -> list[list[Span]]:
    lines = []
    selected_id = selected.get("id") or ""
    selected_title = sanitize(selected.get("title") or "")
    lines.append([Span(f"{sanitize(selected_id)}  ·  {selected_title}", "bold")])

    label_w = 12
    phase = metrics.ticket_phase_title(selected, workspace)
    if metrics.uses_implementation(workspace):
        phase_style = implementation_style(metrics.ticket_phase(selected, workspace))
    else:
        phase_style = status_style(selected.get("status"))
    lines.append(
        [Span(f"{'Phase':<{label_w}}", "muted"), Span(phase, phase_style)]
    )
    tickets_by_id = {str(ticket.get("id") or ""): ticket for ticket in tickets}
    lines.append(
        [
            Span(f"{'Depends on':<{label_w}}", "muted"),
            *_ticket_blocker_spans(selected, workspace, tickets_by_id),
        ]
    )
    raw_scope = selected.get("scope")
    scope = raw_scope.strip() if isinstance(raw_scope, str) else ""
    if scope:
        wrapped = wrap_display(scope, max(10, width - label_w), max_lines=4)
    else:
        wrapped = ["—"]
    lines.append(
        [
            Span(f"{'Scope':<{label_w}}", "muted"),
            Span(sanitize(wrapped[0]), "plain"),
        ]
    )
    for extra in wrapped[1:]:
        lines.append([Span(" " * label_w), Span(sanitize(extra), "plain")])
    lines.append(_divider_line(width))
    return [clip_spans(line, width) for line in lines]


# ---------------------------------------------------------------------------
# Content dispatch and full screen
# ---------------------------------------------------------------------------


TWO_COLUMN_MIN = 96
LEFT_MIN = 26
LEFT_MAX = 34
COLUMN_SEPARATOR = " │ "
VIEW_HEADER_ROWS = 3


def column_widths(width: int) -> tuple[int, int]:
    width = max(1, int(width))
    if width < TWO_COLUMN_MIN:
        return (0, width)
    left_width = min(LEFT_MAX, max(LEFT_MIN, width * 28 // 100))
    right_width = width - left_width - len(COLUMN_SEPARATOR)
    if right_width < 32:
        return (0, width)
    return (left_width, right_width)


def chrome_rows(height: int) -> int:
    height = max(0, int(height))
    if height >= 10:
        return 4
    if height >= 3:
        return 1
    return 0


def main_height(height: int, width: int = 100) -> int:
    height = max(0, int(height))
    return max(0, height - chrome_rows(height) - 2)


def view_rows(main_rows: int, area: str = "portfolio") -> int:
    if area == "dashboard":
        return max(0, int(main_rows))
    return max(0, int(main_rows) - VIEW_HEADER_ROWS)


def area_tabs_line(active_area: str, width: int) -> list[Span]:
    width = max(1, int(width))
    spans: list[Span] = []
    areas = MAIN_AREAS
    if active_area == "flow" and width < 74:
        areas = MAIN_AREAS[:-1]
    for index, area in enumerate(areas, start=1):
        if spans:
            spans.append(Span("   ", "divider"))
        label = f"{index} {AREA_TITLES[area]}"
        if area == active_area:
            token = AREA_TOKENS[area]
            spans.extend([Span("▌ ", token), Span(label, token)])
        else:
            spans.extend([Span("  "), Span(label, "muted")])
    if active_area == "flow":
        token = AREA_TOKENS["flow"]
        spans.extend(
            [Span("   ", "divider"), Span("▌ ", token), Span(AREA_TITLES["flow"], token)]
        )
    if sum(display_width(span.text) for span in spans) > width:
        spans = [span for span in spans if span.style != "divider"]
        if sum(display_width(span.text) for span in spans) > width:
            spans = [span for span in spans if span.style == AREA_TOKENS.get(active_area)]
    return clip_spans(spans, width)


def workspace_context_line(workspace: dict | None, width: int) -> list[Span]:
    width = max(1, int(width))
    if not isinstance(workspace, dict):
        return clip_spans([Span("No workspace selected", "muted")], width)
    title = sanitize(workspace.get("title") or workspace.get("slug") or "Workspace")
    status = str(workspace.get("status") or "unknown")
    requirement = sanitize(workspace.get("requirement") or "")
    raw_stages = workspace.get("stages")
    if not isinstance(raw_stages, list):
        raw_stages = []
    stages = [item for item in raw_stages if isinstance(item, dict)]
    percent = metrics.workspace_percent(workspace)
    core: list[Span] = [*pill_spans(status, status), Span(" "), Span(f"{percent}%", "muted")]
    core_width = display_width(plain_text([core]))
    budget = width - 2 - core_width - 2
    title_text = title if display_width(title) <= budget else truncate_text(title, max(4, budget))
    title_width = display_width(title_text)
    remaining = width - 2 - title_width - 2 - core_width
    requirement_spans: list[Span] = []
    if requirement:
        candidate = [Span(requirement, "muted"), Span("  ")]
        candidate_width = display_width(plain_text([candidate]))
        if candidate_width <= remaining:
            requirement_spans = candidate
            remaining -= candidate_width
    rail_spans: list[Span] = []
    if stages:
        candidate = [*stage_rail_spans(stages), Span("  ")]
        candidate_width = display_width(plain_text([candidate]))
        if candidate_width <= remaining:
            rail_spans = candidate
    spans = [
        Span("◆ ", "grad2"),
        Span(title_text, "bold"),
        Span("  "),
        *requirement_spans,
        *pill_spans(status, status),
        Span(" "),
        *rail_spans,
        Span(f"{percent}%", "muted"),
    ]
    return clip_spans(spans, width)


def _workflow_rail(item: dict, width: int, boxed: bool) -> list[list[Span]]:
    labels = ("需求", "方案", "规格", "工单", "终检", "实施", "验证")
    statuses = workflow.stage_statuses(item)
    count = len(labels)
    gap = 2 if width >= 82 else 1
    cell, extra = divmod(width - gap * (count - 1), count)
    boxed = boxed and cell >= 8
    top, middle, bottom = [], [], []
    for index, (stage, label) in enumerate(zip(workflow.STAGES, labels, strict=True)):
        size = cell + int(index < extra)
        status = statuses[stage]
        glyph, style = stage_glyph(status)
        border = "divider" if status == "pending" else style
        if index:
            top.append(Span(" " * gap))
            bottom.append(Span(" " * gap))
            middle.append(Span("─▶" if gap == 2 else "→", "divider"))
        if size < 6:
            middle.append(Span(glyph if size < 5 else glyph + label, style))
            continue
        padding = size - 6 - 2 * boxed
        if boxed:
            edge = "─" * (size - 2)
            top.append(Span(f"╭{edge}╮", border))
            bottom.append(Span(f"╰{edge}╯", border))
            middle.append(Span("│", border))
        content = " " * (padding // 2) + f"{glyph} {label}" + " " * ((padding + 1) // 2)
        middle.append(Span(content, "selected_strong" if status == "in-progress" else style))
        if boxed:
            middle.append(Span("│", border))
    return [top, middle, bottom] if boxed else [middle]


def _workflow_summary(
    item: dict, selected_ticket: str | None, width: int, height: int
) -> list[list[Span]]:
    tickets = metrics.workspace_tickets(item)
    index = next((i for i, t in enumerate(tickets) if t.get("id") == selected_ticket), 0)
    percent = metrics.display_percent(item)
    lines = []
    if height >= 3:
        basis = "工单验证" if metrics.implementation_progress(item) is not None else "规划进度"
        lines.append(_dashboard_heading(
            [Span(f"工作流 · {basis}  ", "accent"), *progress_spans(percent, 12),
             Span(f" {percent}%", "bold")],
            [Span("✓ 完成   ◐ 进行中   ○ 待办   ! 异常", "muted")], width,
        ))
    lines.extend(_workflow_rail(item, width, boxed=height >= 5))
    if len(lines) >= height:
        return lines
    if not tickets:
        return lines + [[Span("暂无工单", "muted")]]
    if height - len(lines) >= 3:
        lines.append(_dashboard_heading(
            [Span(f"工单  {index + 1}/{len(tickets)}", "accent")],
            [Span("Tab 切换焦点   PgDn 详细流程", "muted")], width,
        ))
    slots = min(len(tickets), height - len(lines))
    start = max(0, min(index - slots // 2, len(tickets) - slots))
    for i in range(start, start + slots):
        ticket = tickets[i]
        selected = i == index
        label = metrics.ticket_status_label(ticket, item)
        style = "selected_strong" if selected else "plain"
        marker = "▌ " if selected else "  "
        title = f"{marker}{_record_text(ticket.get('id'))}  {_record_text(ticket.get('title'))}"
        status = "selected" if selected else _ticket_status_style(ticket, item)
        lines.append(clip_spans([Span(title, style)], max(1, width - 14))
                     + [_field(label, 14, status)])
    if height - len(lines) >= 2:
        lines.append(_divider_line(width))
        details = _selected_ticket_details(tickets[index], item, tickets, width)
        lines.extend(details[:height - len(lines)])
    return lines


def view_body_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    area: str = "portfolio",
    width: int = 80,
    dashboard_height: int = 0,
    board_selection: tuple[int, int] | None = None,
    error: str | None = None,
    now: object = None,
    selected_ticket: str | None = None,
) -> list[list[Span]]:
    payload = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.extend(_error_lines())
    if area == "dashboard":
        if not selected_slug:
            items = metrics.sidebar_workspaces(payload, now)
            selected_slug = items[0].get("slug") if items else None
        item = _workspace(payload, selected_slug)
        details = dashboard_lines(
            payload, selected_slug, selected_ticket=selected_ticket, width=width, now=now,
        )
        if item and 0 < dashboard_height < len(details):
            # Keep expanded cards on the next page unless a tall pane has room for a full stage.
            summary = _workflow_summary(item, selected_ticket, width, dashboard_height)
            lines.extend(summary)
            if dashboard_height - len(summary) < 10:
                lines.extend([] for _ in range(dashboard_height - len(summary)))
        lines.extend(details)
    elif area == "run":
        lines.extend(
            run_lines(
                payload,
                selected_slug,
                error=None,
                width=width,
                selection=board_selection,
                include_title=False,
                include_heading=False,
                now=now,
            )
        )
    elif area == "plan":
        lines.extend(
            detail_lines(
                payload,
                selected_slug,
                error=None,
                width=width,
                include_header=False,
            )
        )
    elif area == "agents":
        snapshot = payload.get("observations")
        if payload.get("scanning"):
            lines.append([Span("Scanning local sessions...", "muted")])
        if snapshot is not None:
            if snapshot.partial:
                lines.append([Span("Incomplete scan · some sources unavailable", "muted")])
            elif not snapshot.rows:
                lines.append([Span("No local sessions found", "muted")])
            rows = snapshot.rows
            selected = payload.get("agent_id")
            if selected:
                start = next((i for i, row in enumerate(rows) if row.id == selected), 0)
                rows = rows[start:start+1] if payload.get("agent_detail") else rows[start:] + rows[:start]
            for item in rows:
                context = "?"
                if item.context is not None:
                    context = f"{item.context:,} tokens"
                    if item.window:
                        percent = 100 * item.context // item.window
                        risk = " critical" if percent >= 85 else " warning" if percent >= 70 else ""
                        context = f"{percent}%{risk}"
                state = "Stale" if item.stale else item.state
                label = "> Codex CLI" if selected == item.id else "Codex CLI"
                lines.append(clip_spans([
                    Span(f"{label}  ", "area_board"),
                    Span(f"{context}  {state}  ", "muted"),
                    Span(sanitize(item.project or "?") + " / " + sanitize(item.model or "?")),
                ], width))
                for link in payload.get("links", ()):
                    if link["session"] == item.id:
                        label = "{workspace} / {ticket} / {role}".format(**link)
                        lines.append(clip_spans([Span(sanitize(label), "accent")], width))
                if selected and not payload.get("agent_detail"):
                    lines.append(clip_spans([Span(sanitize(item.id), "muted")], width))
                    continue
                uncached, output, read, write = item.usage
                summary = (
                    f"Lifetime  In {uncached:,}  Out {output:,}  "
                    f"Cache R {read:,} W {write:,}  Compactions {item.compactions}"
                )
                price = "N/A" if item.lifetime_usd is None else f"${item.lifetime_usd:.4f}"
                lines.append(clip_spans([Span(summary + "  " + price, "muted")], width))
                if item.run_usage is not None:
                    inp, out, cached, created = item.run_usage
                    price = "N/A" if item.run_usd is None else f"${item.run_usd:.4f}"
                    current = f"Current run  In {inp:,}  Out {out:,}  Cache R {cached:,} W {created:,}  {price}"
                    lines.append(clip_spans([Span(current, "muted")], width))
                lines.append(clip_spans([Span(sanitize(item.id), "muted")], width))
            for event in payload.get("recent", ()):
                lines.append(clip_spans([Span(sanitize(event), "muted")], width))
            if snapshot.rows:
                lines.append(clip_spans([Span("Estimated using API rates", "muted")], width))
    elif area == "timeline":
        for _, task, state in payload.get("handoffs", ()):
            lines.append(clip_spans([Span("Handoff ", "accent"), Span(state + "  " + task)], width))
        lines.extend(
            timeline_lines(
                payload,
                selected_slug,
                error=None,
                width=width,
                include_title=False,
                now=now,
            )
        )
    elif area == "flow":
        for link in payload.get("links", ()):
            if link["workspace"] == selected_slug:
                label = "{ticket} {role} / {state} / {session}".format(**link)
                lines.append(clip_spans([Span(sanitize(label), "accent")], width))
        lines.extend(
            graph_lines(
                payload,
                selected_slug,
                error=None,
                width=width,
                include_title=False,
                include_heading=False,
            )
        )
    else:
        lines.extend(
            portfolio_lines(
                payload,
                selected_slug,
                error=None,
                width=width,
                now=now,
            )
        )
    return lines


def _pane_lines(
    data: dict,
    selected_slug: str | None,
    *,
    area: str,
    width: int,
    height: int,
    scroll: int,
    board_selection: tuple[int, int] | None,
    error: str | None,
    now: object = None,
    selected_ticket: str | None = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(0, int(height))
    if height <= 0:
        return []
    if area == "dashboard":
        body = view_body_lines(
            data,
            selected_slug,
            area=area,
            width=width,
            dashboard_height=height,
            board_selection=board_selection,
            error=error,
            now=now,
            selected_ticket=selected_ticket,
        )
        offset = max(0, min(int(scroll), max(0, len(body) - height)))
        lines = [clip_spans(row, width) for row in body[offset : offset + height]]
        while len(lines) < height:
            lines.append(clip_spans([], width))
        return lines
    prefix: list[list[Span]] = [
        area_tabs_line(area, width),
        [Span("Local sessions · all projects", "muted")] if area == "agents" else workspace_context_line(_workspace(data, selected_slug), width),
        clip_spans([], width),
    ]
    body = view_body_lines(
        data,
        selected_slug,
        area=area,
        width=width,
        board_selection=board_selection,
        error=error,
        now=now,
        selected_ticket=selected_ticket,
    )
    lines = [clip_spans(row, width) for row in prefix[:height]]
    rows_left = height - len(lines)
    if rows_left > 0:
        view_height = max(0, height - len(prefix))
        offset = max(0, min(int(scroll), max(0, len(body) - view_height)))
        visible = body[offset : offset + rows_left]
        lines.extend(clip_spans(row, width) for row in visible)
    while len(lines) < height:
        lines.append(clip_spans([], width))
    return lines


def _chrome_lines(
    data: dict,
    project: Path | str,
    width: int,
    height: int,
    *,
    loaded_at: object = None,
    now: object = None,
) -> list[list[Span]]:
    rows = chrome_rows(height)
    if rows <= 0:
        return []
    lines = [
        clip_spans(
            header_line(
                data, project, width, loaded_at=loaded_at, now=now
            ),
            width,
        )
    ]
    if rows >= 4:
        lines.append(_divider_line(width))
        for line in kpi_lines(data, width, now=now):
            lines.append(clip_spans(line, width))
        lines.append(_divider_line(width))
    return lines[:rows]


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


def _show_recent_changes(rows: int) -> bool:
    # Keep the stage pane usable in short terminals.
    return rows >= 18


def _dashboard_fixed_height(rows: int) -> int:
    return 12 if _show_recent_changes(rows) else 10


def dashboard_list_height(count: int, rows: int) -> int:
    workflow_rows = 5 if rows >= 18 else 2
    available = rows - _dashboard_fixed_height(rows) - workflow_rows
    return min(count, max(1, min(rows // 3, available)))


def dashboard_pane_height(count: int, rows: int) -> int:
    # Header, two project rows, two risk rows, columns, three details, optional events and footer.
    return max(0, rows - _dashboard_fixed_height(rows) - dashboard_list_height(count, rows))


def _record_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return "未记录"
    return sanitize(value.strip())


def _problem(item: dict) -> str:
    implementation = item.get("implementation") or {}
    attention = item.get("attention") or {}
    if attention.get("message"):
        return _record_text(attention["message"])
    for source in (item, implementation):
        problems = source.get("problems")
        if isinstance(problems, list) and problems:
            return _record_text(problems[0])
    if implementation.get("integration") == "failed":
        return "集成失败"
    for phase, label in (("failed", "失败"), ("blocked", "阻塞")):
        entries = metrics.execution_tickets(item, phase)
        if entries:
            entry = entries[0]
            return f"{_record_text(entry.get('id'))} {label} {_record_text(entry.get('note'))}"
        for ticket in item.get("tickets") or []:
            if metrics.ticket_phase(ticket, item) == phase:
                return f"{_record_text(ticket.get('id'))} {label}"
        if implementation.get("status") == phase:
            return f"执行{label}"
    return "待确认" if metrics.awaiting_confirmation(item) else "未记录"


def _risk_lines(workspaces: list[dict]) -> list[list[Span]]:
    blocker = metrics.dashboard_blocker(workspaces)
    owner = blocker or workspaces[0]
    slug = _record_text(owner.get("slug"))
    next_id = (metrics.execution_summary(owner) or {}).get("next")
    if blocker:
        risk = [Span(f"! 当前阻塞 {slug}  ", "red"), Span("Home 定位  ", "muted"),
                Span(_problem(blocker), "bold")]
    else:
        risk = [Span("当前阻塞 暂无", "muted")]
    return [risk, [Span("→ 下一步 ", "accent"), Span(_record_text(next_id)),
                   Span(f"  · {slug}", "muted")]]


def _context_lines(item: dict, width: int) -> list[list[Span]]:
    integration = (item.get("implementation") or {}).get("integration")
    result = {"passed": "集成通过", "failed": "集成失败"}.get(integration, "未记录")
    paths = [path for stage in item.get("stages") or [] if isinstance(stage, dict)
             for path in stage.get("artifacts") or [] if isinstance(path, str)]
    docs = f".sek/planning/{item.get('slug')}/" + " · ".join(paths) if paths else None
    goal = truncate_text(_record_text(item.get("goal")), width - 24)
    return [
        clip_spans([Span("目标 ", "accent"), Span(goal)], max(1, width - 18))
        + [Span("结果 ", "accent"), Span(result)],
        [Span("问题 ", "accent"), Span(_problem(item))],
        [Span("文档 ", "accent"), Span(_record_text(docs))],
    ]


def _record_time(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else "未记录"


_HANDOFF_EVENTS = {
    "verification_pass": ("验证", "验证通过"),
    "verification_failure": ("验证", "验证失败"),
    "verification_retry": ("验证", "验证重试"),
    "report_confirmed": ("确认", "报告已确认"),
    "report_rejected": ("确认", "报告已拒绝"),
    "awaiting_confirmation": ("确认", "等待确认"),
}


def _recent_changes(workspaces: list[dict], now: object) -> list[list[Span]]:
    pending = ["验证", "确认"]
    lines = []
    for row in _timeline_events({"workspaces": workspaces}, now):
        kind = row["event_type"]
        if kind not in _HANDOFF_EVENTS:
            continue
        category, label = _HANDOFF_EVENTS[kind]
        if category not in pending:
            continue
        pending.remove(category)
        ticket = "  " + _record_text(row["ticket"]) if row["ticket"] else ""
        lines.append([
            Span(f"{_record_time(row['timestamp'])} UTC  ", "muted"),
            Span(f"{label}  ", EVENT_STYLES[kind]),
            Span(_record_text(row["workspace"]) + ticket),
        ])
        if not pending:
            break
    for category in pending:
        lines.append([Span(f"{category} 未记录", "muted")])
    lines[0].insert(0, Span("最近变化  ", "accent"))
    lines[1].insert(0, Span("          "))
    return lines


def _overview_lines(
    data: dict, selected_slug: str | None, width: int, height: int,
    error: str | None, now: object,
) -> list[list[Span]]:
    if error:
        hint = "status script not installed" if "status script is not installed" in error else "按 r 重试"
        return [[Span(f"读取错误 · Status error · {hint}", "error")]]
    workspaces = metrics.sidebar_workspaces(data, now)
    all_items = workspaces
    if "all_workspaces" in data:
        all_items = metrics.sidebar_workspaces({"workspaces": data["all_workspaces"]}, now)
    goal = _record_text(data.get("project_goal"))
    version = _record_text(data.get("project_version"))
    times = [metrics.parse_time(item.get("updated_at")) for item in all_items]
    latest = max(filter(None, times), default=None)
    lines = [
        clip_spans([Span(f"项目目标 {goal}", "bold")], max(1, width - 24))
        + [Span(f"当前版本 {version}", "accent")],
        [Span(f"记录更新 {_record_time(latest)} UTC", "muted")],
    ]
    if not all_items:
        return lines + [[Span("WORKSPACES · 暂无规划记录 · No planning workspaces", "muted")]]
    counts = [
        metrics.implementation_progress(item) or (0, len(item.get("tickets") or []))
        for item in all_items
    ]
    verified = sum(pair[0] for pair in counts)
    total = sum(pair[1] for pair in counts)
    labels = [metrics.delivery_label(item, now) for item in all_items]
    complete = labels.count("已完成")
    lines[1].append(Span(
        f"    工单验证 {verified}/{total}    工作区完成 {complete}/{len(all_items)}", "bold"
    ))
    risk = _risk_lines(all_items)
    lines = lines + risk if height >= 8 else risk[:max(1, height - 3)]
    if not workspaces:
        return lines + [[Span("当前工作 · 无匹配工作区", "muted")]]
    by_slug = {
        item.get("slug"): (count, label, timestamp)
        for item, count, label, timestamp in zip(all_items, counts, labels, times)
    }
    name_width = max(8, width - 40)
    if height >= 6:
        lines.append(clip_spans([Span(f"当前工作 · WORKSPACES  {len(workspaces)}", "accent")], name_width)
                     + [Span("进度      状态        更新时间 (UTC)", "muted")])
    selected = next((i for i, item in enumerate(workspaces) if item.get("slug") == selected_slug), 0)
    size = dashboard_list_height(len(workspaces), height)
    start = max(0, min(selected - size // 2, len(workspaces) - size))
    for index in range(start, start + size):
        item = workspaces[index]
        slug = item.get("slug")
        title = _record_text(item.get("title"))
        style = "selected" if index == selected else "plain"
        marker = "▌ ●" if index == selected else "  ○"
        (done, count), label, timestamp = by_slug[slug]
        name = truncate_text(f"{marker} {slug} · {title}", name_width - 1)
        lines.append(
            clip_spans([Span(name, style)], name_width - 1) + [Span(" ")]
            + clip_spans([Span(f"{done}/{count}", style)], 10)
            + clip_spans([Span(label, "red" if label == "集成失败" else style)], 12)
            + [Span(_record_time(timestamp), "muted")]
        )
    lines.extend(_context_lines(workspaces[selected], width))
    if _show_recent_changes(height):
        lines.extend(_recent_changes(all_items, now))
    return lines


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
    loaded_at: object = None,
    now: object = None,
    selected_ticket: str | None = None,
    focus: str = "workspace",
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    payload = data if isinstance(data, dict) else {}
    footer_spans = (
        prompt_line(prompt[0], prompt[1])
        if prompt is not None
        else footer_line(
            active_area, filter_text=filter_text, notice=notice, focus=focus
        )
    )
    footer = clip_spans(footer_spans, width)
    if height == 1:
        return [footer]
    if height == 2 and active_area == "dashboard":
        rows = _overview_lines(payload, selected_slug, width, height, error, now)
        return [clip_spans(row, width) for row in (rows + [footer])[:2]]
    if height == 2:
        header = clip_spans(
            header_line(
                payload, project, width, loaded_at=loaded_at, now=now
            ),
            width,
        )
        return [header, footer]

    if active_area == "dashboard":
        lines = _overview_lines(payload, selected_slug, width, height, error, now)
        if height >= 10 and not error:
            lines.insert(0, header_line(payload, project, width, loaded_at=loaded_at, now=now))
        remaining = dashboard_pane_height(len(payload.get("workspaces") or []), height)
        if remaining > 0 and payload.get("workspaces") and not error:
            lines.extend(_pane_lines(
                payload, selected_slug, area=active_area, width=width, height=remaining,
                scroll=scroll, board_selection=board_selection, error=None, now=now,
                selected_ticket=selected_ticket,
            ))
        lines = [clip_spans(line, width) for line in lines[:height - 1]]
        while len(lines) < height - 1:
            lines.append(clip_spans([], width))
        return lines + [footer]

    chrome = _chrome_lines(
        payload, project, width, height, loaded_at=loaded_at, now=now
    )
    main_rows = main_height(height)
    body: list[list[Span]] = []
    if main_rows > 0:
        left_width, right_width = column_widths(width)
        if left_width:
            left = sidebar_lines(
                payload,
                selected_slug,
                width=left_width,
                height=main_rows,
                now=now,
            )
            pane = _pane_lines(
                payload,
                selected_slug,
                area=active_area,
                width=right_width,
                height=main_rows,
                scroll=scroll,
                board_selection=board_selection,
                error=error,
                now=now,
                selected_ticket=selected_ticket,
            )
            for row in range(main_rows):
                left_row = (
                    left[row] if row < len(left) else clip_spans([], left_width)
                )
                right_row = (
                    pane[row] if row < len(pane) else clip_spans([], right_width)
                )
                combined = (
                    clip_spans(left_row, left_width)
                    + [Span(COLUMN_SEPARATOR, "divider")]
                    + clip_spans(right_row, right_width)
                )
                body.append(clip_spans(combined, width))
        else:
            nav_height = 0
            if main_rows >= 6:
                nav_height = min(max(3, main_rows // 3), main_rows - 3)
            nav = (
                sidebar_lines(
                    payload,
                    selected_slug,
                    width=width,
                    height=nav_height,
                    now=now,
                )
                if nav_height > 0
                else []
            )
            nav = nav[:nav_height]
            pane_height = main_rows - len(nav)
            pane = (
                _pane_lines(
                    payload,
                    selected_slug,
                    area=active_area,
                    width=width,
                    height=pane_height,
                    scroll=scroll,
                    board_selection=board_selection,
                    error=error,
                    now=now,
                    selected_ticket=selected_ticket,
                )
                if pane_height > 0
                else []
            )
            for row in range(main_rows):
                if row < len(nav):
                    body.append(clip_spans(nav[row], width))
                else:
                    index = row - len(nav)
                    body.append(
                        clip_spans(pane[index], width)
                        if index < len(pane)
                        else clip_spans([], width)
                    )

    lines = chrome + body[:main_rows]
    while len(lines) < len(chrome) + main_rows:
        lines.append(clip_spans([], width))
    lines.append(_divider_line(width))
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
    active_area: str = "portfolio",
    board_selection: tuple[int, int] | None = None,
    filter_text: str = "",
    notice: str = "",
    prompt: tuple[str, str] | None = None,
    loaded_at: object = None,
    now: object = None,
    selected_ticket: str | None = None,
    focus: str = "workspace",
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    framed = width >= FRAME_MIN_WIDTH and height >= FRAME_MIN_HEIGHT
    inner_width, inner_height = frame_inner_size(width, height)
    moment = _resolve_now(now)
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
        loaded_at=loaded_at,
        now=moment,
        selected_ticket=selected_ticket,
        focus=focus,
    )
    if not framed:
        return lines
    return _frame_lines(lines, width, height)
