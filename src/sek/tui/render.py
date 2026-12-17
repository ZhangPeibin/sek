"""Pure terminal rendering for the planning tracker TUI.

Everything here returns plain styled spans, so screen content, layout, colours,
scrolling, and escaping can be tested without a real terminal.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path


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


def main_height(height: int) -> int:
    return max(0, int(height) - 4)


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


def _ticket_lines(ticket: dict, workspace: dict) -> list[list[Span]]:
    ticket_id = sanitize(ticket.get("id") or "")
    title = sanitize(ticket.get("title") or "")
    status = sanitize(ticket.get("status") or "")
    acceptance = ticket.get("acceptance") if isinstance(ticket.get("acceptance"), dict) else {}
    checked = acceptance.get("checked", 0)
    total = acceptance.get("total", 0)
    lines = [
        [
            Span("    "),
            Span(ticket_id, "bold"),
            Span("  " + title),
            Span("  "),
            Span("["),
            Span(status, status_style(status)),
            Span("]"),
        ]
    ]
    detail = [Span(f"      acceptance {checked}/{total}", "muted")]
    blocked = [sanitize(item) for item in ticket.get("blocked_by") or []]
    if blocked:
        detail.append(Span("  blocked by " + ", ".join(blocked), "yellow"))
    lines.append(detail)
    issue = ticket.get("issue")
    has_issue = isinstance(issue, int) and not isinstance(issue, bool)
    published = workspace.get("published") if isinstance(workspace.get("published"), dict) else {}
    repo = sanitize(published.get("repo") or "")
    if has_issue and repo:
        url = f"https://github.com/{repo.strip('/')}/issues/{issue}"
        lines.append([Span("        link ", "muted"), Span(url, "blue")])
    elif has_issue:
        lines.append([Span(f"        issue #{issue}", "muted")])
    return lines


def detail_lines(data: dict | None, selected_slug: str | None, *, error: str | None = None) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    lines: list[list[Span]] = []
    if error:
        lines.append([Span("Status error", "error")])
        lines.append([Span(sanitize(error), "error")])
        lines.append([Span("Press r to retry or q to quit.", "muted")])
        lines.append([])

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
        style = "yellow" if attention.get("kind") == "approval" else "red"
        lines.append([])
        heading = [Span("Attention", "bold"), Span("  "), Span(kind or "attention", style)]
        if stage:
            heading.append(Span(f" at {sanitize(stage)}", style))
        lines.append(heading)
        lines.append([Span(sanitize(attention.get("message") or ""), style)])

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
        lines.append(
            [
                Span(feature_id, "bold"),
                Span("  " + feature_title, "bold"),
                Span("  "),
                Span("[spec ready]" if ready else "[spec not ready]", "green" if ready else "yellow"),
            ]
        )
        feature_tickets = [
            tickets_by_id[item]
            for item in feature.get("tickets") or []
            if item in tickets_by_id
        ]
        if not feature_tickets:
            lines.append([Span("    (no tickets)", "muted")])
        for ticket in feature_tickets:
            grouped.add(str(ticket.get("id")))
            lines.extend(_ticket_lines(ticket, workspace))

    ungrouped = [
        ticket
        for ticket in tickets
        if isinstance(ticket, dict) and ticket.get("id") not in grouped
    ]
    if ungrouped:
        lines.append([])
        lines.append([Span("Other tickets", "bold")])
        for ticket in ungrouped:
            lines.extend(_ticket_lines(ticket, workspace))
    if not features and not tickets:
        lines.append([Span("Tickets", "bold")])
        lines.append([Span("  (no tickets)", "muted")])
    return lines


def sidebar_lines(data: dict | None, selected_slug: str | None) -> list[list[Span]]:
    data = data if isinstance(data, dict) else {}
    workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
    lines: list[list[Span]] = [
        [Span("Workspaces", "bold"), Span(f" ({len(workspaces)})", "muted")]
    ]
    if not workspaces:
        lines.append([Span("  (none)", "muted")])
    for workspace in workspaces:
        if not isinstance(workspace, dict):
            continue
        raw_slug = workspace.get("slug") or ""
        slug = sanitize(raw_slug)
        status = sanitize(workspace.get("status") or "")
        selected = raw_slug == selected_slug
        style = status_style(status)
        lines.append(
            [
                Span("▶ " if selected else "  ", "accent" if selected else "muted"),
                Span("● ", style),
                Span(slug, "selected" if selected else "plain"),
                Span("  "),
                Span(status, style),
            ]
        )
    return lines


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


def overview_path_line(data: dict, project: Path | str) -> list[Span]:
    summary = _summary(data)
    return [
        Span("Overview  ", "bold"),
        Span("path ", "muted"),
        Span(sanitize(project), "bold"),
        Span("   workspaces "),
        Span(str(summary["workspaces"]), "bold"),
    ]


def overview_metrics_line(data: dict) -> list[Span]:
    summary = _summary(data)
    by_status = summary["by_status"]
    spans: list[Span] = [Span("  ", "plain")]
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
            spans.append(Span("  ·  ", "muted"))
        spans.append(Span(f"{name} "))
        spans.append(Span(str(count), style))
    return spans


def render_screen(
    data: dict | None,
    *,
    project: Path | str,
    selected_slug: str | None = None,
    scroll: int = 0,
    error: str | None = None,
    width: int = 100,
    height: int = 30,
) -> list[list[Span]]:
    width = max(1, int(width))
    height = max(1, int(height))
    payload = data if isinstance(data, dict) else {}
    top = [
        header_line(payload, project),
        overview_path_line(payload, project),
        overview_metrics_line(payload),
    ]
    if height <= 3:
        return [clip_spans(line, width) for line in top[:height]]

    lines: list[list[Span]] = [clip_spans(line, width) for line in top]
    main_rows = main_height(height)
    if main_rows > 0:
        detail = detail_lines(payload, selected_slug, error=error)
        side = sidebar_lines(payload, selected_slug)
        offset = max(0, min(int(scroll), max(0, len(detail) - main_rows)))
        if width < 4:
            for row in range(main_rows):
                detail_row = detail[offset + row] if offset + row < len(detail) else []
                lines.append(clip_spans(detail_row, width))
        else:
            left_width = min(32, max(1, width // 3))
            left_width = min(left_width, width - 3)
            right_width = width - left_width - 1
            for row in range(main_rows):
                left = side[row] if row < len(side) else []
                detail_row = detail[offset + row] if offset + row < len(detail) else []
                combined = (
                    clip_spans(left, left_width)
                    + [Span("│", "border")]
                    + clip_spans(detail_row, right_width)
                )
                lines.append(clip_spans(combined, width))
    footer = [
        Span(
            " ↑/↓ or j/k select · PgUp/PgDn scroll · r refresh · q quit",
            "muted",
        )
    ]
    lines.append(clip_spans(footer, width))
    return lines[:height]
