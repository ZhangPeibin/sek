"""Pure terminal rendering for the planning tracker TUI.

Everything here returns plain styled spans, so screen content, layout, colours,
scrolling, graph layout, and escaping can be tested without a real terminal.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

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
    "needs-attention": "red",
    "invalid": "gray",
    "invalid-done": "gray",
    "pending": "gray",
    "empty": "gray",
}


def status_style(status: object) -> str:
    return STATUS_STYLES.get(str(status), "gray")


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


def main_height(height: int, width: int = 100) -> int:
    height = max(0, int(height))
    if height < 5:
        return 0
    if int(width) < 10:
        return max(0, height - 5)
    if height < 7:
        return 0
    return height - 7


def panel_widths(width: int) -> tuple[int, int]:
    width = max(1, int(width))
    if width < 10:
        return (0, width)
    usable = width - 7
    left_width = min(40, max(1, usable * 2 // 5))
    left_width = min(left_width, usable - 1)
    right_width = usable - left_width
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


def _badge(label: str) -> list[Span]:
    return [Span("["), Span(sanitize(label), status_style(label)), Span("]")]


def _error_lines(error: str) -> list[list[Span]]:
    return [
        [Span("Status error", "error")],
        [Span(sanitize(error), "error")],
        [Span("Press r to retry or q to quit.", "muted")],
        [],
    ]


def _card_lines(
    title_spans: list[Span],
    body_lines: list[list[Span]],
    width: int,
    *,
    border_style: str = "border",
) -> list[list[Span]]:
    width = max(0, int(width))
    if width < 8:
        return [title_spans] + body_lines
    inner_top = width - 5
    top = (
        [Span("╭─ ", border_style)]
        + clip_spans(title_spans, inner_top)
        + [Span(" ╮", border_style)]
    )
    inner = width - 4
    lines = [top]
    for body in body_lines or [[Span("")]]:
        lines.append(
            [Span("│ ", border_style)]
            + clip_spans(body, inner)
            + [Span(" │", border_style)]
        )
    lines.append([Span("╰" + "─" * (width - 2) + "╯", border_style)])
    return lines


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _ticket_lines(ticket: dict, workspace: dict) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(ticket.get("status") or "")
    lines = [
        [
            Span("  "),
            Span(ticket_id, "bold"),
            Span("  " + title),
            Span("  "),
            Span("["),
            Span(status, status_style(status)),
            Span("]"),
        ]
    ]
    detail: list[Span] = []
    acceptance = ticket.get("acceptance")
    if isinstance(acceptance, dict):
        checked = acceptance.get("checked")
        total = acceptance.get("total")
        if _is_int(checked) and _is_int(total) and total > 0:
            detail.extend(
                [
                    Span("    acceptance ", "muted"),
                    Span(f"{sanitize(checked)}/{sanitize(total)}", "muted"),
                ]
            )
    blocked = [sanitize(item) for item in ticket.get("blocked_by") or []]
    if blocked:
        if detail:
            detail.append(Span("  "))
        else:
            detail.append(Span("    "))
        detail.append(Span("blocked by " + ", ".join(blocked), "yellow"))
    if detail:
        lines.append(detail)
    issue = ticket.get("issue")
    has_issue = _is_int(issue)
    published = workspace.get("published") if isinstance(workspace.get("published"), dict) else {}
    repo = sanitize(published.get("repo") or "")
    if has_issue and repo:
        url = f"https://github.com/{repo.strip('/')}/issues/{issue}"
        lines.append([Span("      link ", "muted"), Span(url, "blue")])
    elif has_issue:
        lines.append([Span(f"      issue #{issue}", "muted")])
    return lines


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
    lines.append([Span(title, "title")])
    lines.append(
        [
            Span("REQ "),
            Span(requirement, "bold"),
            Span("   status "),
            *_badge(status),
            Span("   stage "),
            Span(current, "bold"),
        ]
    )

    attention = workspace.get("attention")
    if isinstance(attention, dict):
        kind = sanitize(attention.get("kind") or "")
        stage = attention.get("stage")
        attention_style = "yellow" if attention.get("kind") == "approval" else "red"
        title_spans = [Span("Attention", attention_style), Span("  ", attention_style)]
        title_spans.append(Span(kind or "attention", attention_style))
        if stage:
            title_spans.append(Span(f" at {sanitize(stage)}", attention_style))
        message_lines = [[Span(sanitize(attention.get("message") or ""), attention_style)]]
        lines.append([])
        lines.extend(
            _card_lines(
                title_spans,
                message_lines,
                width,
                border_style=attention_style,
            )
        )

    lines.append([])
    lines.append([Span("Stages", "bold")])
    stages = workspace.get("stages") if isinstance(workspace.get("stages"), list) else []
    if stages:
        for stage in stages:
            if not isinstance(stage, dict):
                continue
            stage_id = sanitize(stage.get("id") or "")
            stage_status = sanitize(stage.get("status") or "")
            style = status_style(stage_status)
            lines.append([Span("  ● ", style), Span(f"{stage_id:<12}"), Span(stage_status, style)])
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
    lines.append([Span("Features", "bold")])
    if not features:
        lines.append([Span("  (no features)", "muted")])
    grouped: set[str] = set()
    for feature in features:
        if not isinstance(feature, dict):
            continue
        feature_id = sanitize(feature.get("id") or "")
        feature_title = sanitize(feature.get("title") or "")
        ready = bool(feature.get("spec_ready"))
        title_spans = [
            Span(feature_id, "bold"),
            Span("  " + feature_title, "bold"),
            Span("  "),
            Span("[spec ready]" if ready else "[spec not ready]", "green" if ready else "yellow"),
        ]
        feature_tickets = [
            tickets_by_id[item]
            for item in feature.get("tickets") or []
            if item in tickets_by_id
        ]
        body: list[list[Span]] = []
        if not feature_tickets:
            body.append([Span("  (no tickets)", "muted")])
        for ticket in feature_tickets:
            grouped.add(str(ticket.get("id")))
            body.extend(_ticket_lines(ticket, workspace))
        lines.extend(_card_lines(title_spans, body, width))

    ungrouped = [
        ticket
        for ticket in tickets
        if isinstance(ticket, dict) and ticket.get("id") not in grouped
    ]
    if ungrouped:
        lines.append([])
        body = []
        for ticket in ungrouped:
            body.extend(_ticket_lines(ticket, workspace))
        lines.extend(_card_lines([Span("Other tickets", "bold")], body, width))
    if not features and not tickets:
        lines.append([Span("Tickets", "bold")])
        lines.append([Span("  (no tickets)", "muted")])
    return lines


def _graph_header(workspace: dict) -> list[Span]:
    title = sanitize(workspace.get("title") or workspace.get("slug") or "Workspace")
    return [Span("Ticket flow", "title"), Span("  ·  "), Span(title, "bold")]


def _graph_footer_hint(view: str) -> str:
    if view == "graph":
        return " ↑/↓ or j/k select · PgUp/PgDn scroll · g tracking · r refresh · q quit"
    return " ↑/↓ or j/k select · PgUp/PgDn scroll · g flow · r refresh · q quit"


def _node_spans(ticket: dict) -> list[Span]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(ticket.get("status") or "")
    style = status_style(status)
    return [
        Span("  ● ", style),
        Span(f"[{ticket_id}]", "bold"),
        Span(" " + title),
        Span("  ["),
        Span(status, style),
        Span("]"),
    ]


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


def _graph_wide_lines(layout: GraphLayout) -> list[list[Span]]:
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
        lines.append([Span(f"Level {level_index}", "bold"), Span(f"  ({len(nodes)})", "muted")])
        for ticket in nodes:
            lines.append(_node_spans(ticket))
            ticket_id = sanitize(ticket.get("id") or "")
            for target in outgoing.get(str(ticket.get("id")), []):
                lines.append([Span(f"      {ticket_id} ──▶ {sanitize(target)}", "muted")])
    missing = _graph_missing_lines(layout)
    if missing:
        lines.append([])
        lines.extend(missing)
    return lines


def _graph_narrow_lines(layout: GraphLayout) -> list[list[Span]]:
    lines: list[list[Span]] = []
    if layout.cycle_nodes:
        lines.append(
            [
                Span("Cycle detected among: ", "red"),
                Span(", ".join(sanitize(item) for item in layout.cycle_nodes), "red"),
            ]
        )
    for level_index, nodes in enumerate(layout.levels):
        lines.append([Span(f"Level {level_index}", "bold")])
        for ticket in nodes:
            ticket_id = sanitize(ticket.get("id") or "")
            title = sanitize(ticket.get("title") or "")
            status = sanitize(ticket.get("status") or "")
            style = status_style(status)
            lines.append(
                [
                    Span("  - ", style),
                    Span(f"[{ticket_id}]", "bold"),
                    Span(" " + title),
                    Span("  ["),
                    Span(status, style),
                    Span("]"),
                ]
            )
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

    lines.append(_graph_header(workspace))
    tickets = workspace.get("tickets") if isinstance(workspace.get("tickets"), list) else []
    if not tickets:
        lines.append([Span("No tickets in this workspace.", "muted")])
        return lines
    layout = build_graph(workspace)
    lines.append([])
    if width < 60:
        lines.extend(_graph_narrow_lines(layout))
    else:
        lines.extend(_graph_wide_lines(layout))
    return lines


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
    return f"{completed}/5"


def _highlight_row(spans: list[Span], selected: bool, width: int) -> list[Span]:
    clipped = clip_spans(spans, width)
    if not selected:
        return clipped
    keep_styles = {"green", "blue", "yellow", "red", "gray", "accent"}
    return [
        span if span.style in keep_styles else Span(span.text, "selected")
        for span in clipped
    ]


def _workspace_row_lines(workspace: dict, selected: bool, width: int) -> list[list[Span]]:
    raw_slug = workspace.get("slug") or ""
    slug = sanitize(raw_slug)
    status = sanitize(workspace.get("status") or "")
    style = status_style(status)
    attention = workspace.get("attention")
    marker = "▌ " if selected else "  "
    marker_style = "accent" if selected else "muted"
    if width >= 24:
        lines: list[list[Span]] = []
        first: list[Span] = [Span(marker, marker_style), Span("● ", style)]
        if isinstance(attention, dict):
            attention_style = "yellow" if attention.get("kind") == "approval" else "red"
            first.append(Span("! ", attention_style))
        first.append(Span(slug, "plain"))
        lines.append(first)

        requirement = sanitize(workspace.get("requirement") or "—")
        progress = _stage_progress(workspace)
        features = workspace.get("features") if isinstance(workspace.get("features"), list) else []
        tickets = workspace.get("tickets") if isinstance(workspace.get("tickets"), list) else []
        counts = f"{len(features)}F · {len(tickets)}T"
        base_text = f"  {status} · {requirement} · {progress}"
        second: list[Span] = [
            Span("  "),
            Span(status, style),
            Span(" · ", "muted"),
            Span(requirement, "bold"),
            Span(" · ", "muted"),
            Span(progress, "muted"),
        ]
        if display_width(base_text) + display_width(" · " + counts) <= width:
            second.extend([Span(" · ", "muted"), Span(counts, "muted")])
        lines.append(second)
    elif width >= 10:
        lines = [[Span(marker, marker_style), Span("● ", style), Span(slug, "plain")]]
    else:
        lines = [[Span("▌" if selected else " ", marker_style), Span("● ", style)]]
    return [_highlight_row(line, selected, width) for line in lines]


def sidebar_lines(
    data: dict | None,
    selected_slug: str | None,
    *,
    width: int = 32,
    height: int | None = None,
) -> list[list[Span]]:
    width = max(1, int(width))
    data = data if isinstance(data, dict) else {}
    raw_workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    workspaces = [item for item in raw_workspaces if isinstance(item, dict)]
    attention_count = sum(1 for item in workspaces if item.get("attention"))
    active_count = sum(1 for item in workspaces if item.get("status") == "in-progress")
    header = [
        clip_spans([Span("Workspaces", "bold"), Span(f" ({len(workspaces)})", "muted")], width),
        clip_spans(
            [
                Span(str(attention_count), "red" if attention_count else "gray"),
                Span(" attention", "muted"),
                Span(" · ", "muted"),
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
        list_lines.append(clip_spans([Span(f"── {label} ──", "muted")], width))
        for workspace in items:
            raw_slug = workspace.get("slug")
            selected = isinstance(raw_slug, str) and raw_slug == selected_slug
            row_lines = _workspace_row_lines(workspace, selected, width)
            start = len(list_lines)
            list_lines.extend(row_lines)
            if selected:
                selected_indices.extend(range(start, start + len(row_lines)))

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


def header_line(data: dict, project: Path | str) -> list[Span]:
    overall = project_status(data)
    style = status_style(overall)
    return [
        Span(" sek ", "title"),
        Span("│ ", "border"),
        Span("project ", "muted"),
        Span(sanitize(project), "bold"),
        Span("   "),
        Span("● ", style),
        Span(overall, style),
        Span("   "),
        Span("[r] Refresh", "bold"),
        Span("   "),
        Span(f"updated {sanitize(last_updated(data))}", "muted"),
    ]


def metrics_line(data: dict) -> list[Span]:
    summary = _summary(data)
    by_status = summary["by_status"]
    spans: list[Span] = []
    parts: list[tuple[str, int, str]] = []
    for name in ("done", "in-progress", "invalid-done", "invalid"):
        count = by_status.get(name, 0)
        if not isinstance(count, int):
            count = 0
        parts.append((name, count, status_style(name)))
    parts.append(("attention", summary["attention"], "red" if summary["attention"] else "gray"))
    parts.append(("features", summary["features"], "bold"))
    parts.append(("tickets", summary["tickets"], "bold"))
    parts.append(("published", summary["published_issues"], "bold"))
    for index, (name, count, style) in enumerate(parts):
        if index:
            spans.append(Span(" · ", "muted"))
        spans.append(Span(f"{name} "))
        spans.append(Span(str(count), style))
    return spans


def metrics_box_lines(data: dict, width: int) -> list[list[Span]]:
    width = max(1, int(width))
    body = metrics_line(data)
    if width >= 6:
        top = [Span("╭" + "─" * (width - 2) + "╮", "border")]
        inner = width - 4
        middle = (
            [Span("│ ", "border")]
            + clip_spans(body, inner)
            + [Span(" │", "border")]
        )
        bottom = [Span("╰" + "─" * (width - 2) + "╯", "border")]
        return [top, middle, bottom]
    top = clip_spans([Span("╭" + "─" * max(0, width - 2) + "╮", "border")], width)
    middle = clip_spans(body, width)
    bottom = clip_spans([Span("╰" + "─" * max(0, width - 2) + "╯", "border")], width)
    return [top, middle, bottom]


def footer_line(view: str = "tracking") -> list[Span]:
    return [Span(_graph_footer_hint(view), "muted")]


def render_screen(
    data: dict | None,
    *,
    project: Path | str,
    selected_slug: str | None = None,
    scroll: int = 0,
    error: str | None = None,
    width: int = 100,
    height: int = 30,
    view: str = "tracking",
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    payload = data if isinstance(data, dict) else {}
    top = [header_line(payload, project), *metrics_box_lines(payload, width)]
    if height <= len(top):
        return [clip_spans(line, width) for line in top[:height]]

    lines: list[list[Span]] = [clip_spans(line, width) for line in top]
    if height < 7:
        if height > 5:
            lines.append(clip_spans([], width))
        lines.append(clip_spans(footer_line(view), width))
        return lines[:height]

    left_width, right_width = panel_widths(width)
    content_width = right_width if left_width else width
    if view == "graph":
        detail = graph_lines(
            payload,
            selected_slug,
            error=error,
            width=content_width,
        )
    else:
        detail = detail_lines(
            payload,
            selected_slug,
            error=error,
            width=content_width,
        )
    main_rows = main_height(height, width)
    side = (
        sidebar_lines(payload, selected_slug, width=left_width, height=main_rows)
        if left_width
        else []
    )
    offset = max(0, min(int(scroll), max(0, len(detail) - main_rows)))
    if not left_width:
        for row in range(main_rows):
            detail_row = detail[offset + row] if offset + row < len(detail) else []
            lines.append(clip_spans(detail_row, width))
    else:
        lines.append(
            [Span("╭", "border")]
            + [Span("─" * (left_width + 2), "border")]
            + [Span("┬", "border")]
            + [Span("─" * (right_width + 2), "border")]
            + [Span("╮", "border")]
        )
        for row in range(main_rows):
            left = side[row] if row < len(side) else []
            detail_row = detail[offset + row] if offset + row < len(detail) else []
            combined = (
                [Span("│ ", "border")]
                + clip_spans(left, left_width)
                + [Span(" │ ", "border")]
                + clip_spans(detail_row, right_width)
                + [Span(" │", "border")]
            )
            lines.append(clip_spans(combined, width))
        lines.append(
            [Span("╰", "border")]
            + [Span("─" * (left_width + 2), "border")]
            + [Span("┴", "border")]
            + [Span("─" * (right_width + 2), "border")]
            + [Span("╯", "border")]
        )
    lines.append(clip_spans(footer_line(view), width))
    return lines[:height]
