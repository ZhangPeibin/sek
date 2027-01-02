"""Responsive terminal panels for the planning monitor."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import metrics, workflow
from .cells import Span, clip_spans, display_width, sanitize, stage_glyph, truncate_text, wrap_display
from .pulls import PullView

Line = list[Span]


def record_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return "未记录"
    return sanitize(value.strip())


def problem(item: dict) -> str:
    if item.get("selected_feature"):
        # Only failures on the feature's own tickets are local blockers.
        return _ticket_problem(item, {})
    implementation = item.get("implementation") or {}
    attention = item.get("attention") or {}
    if implementation.get("integration_reason"):
        return record_text(implementation["integration_reason"])
    if implementation.get("report") in ("conflict", "unavailable"):
        return _REPORT_LABELS[implementation["report"]]
    if attention.get("message"):
        return record_text(attention["message"])
    for source in (item, implementation):
        problems = source.get("problems")
        if isinstance(problems, list) and problems:
            return record_text(problems[0])
    if implementation.get("integration") == "failed":
        return "集成失败"
    reason = _ticket_problem(item, implementation)
    if reason == "未记录" and metrics.awaiting_confirmation(item):
        return "待确认"
    return reason


def _ticket_problem(item: dict, implementation: dict) -> str:
    for ticket in metrics.workspace_tickets(item):
        if ticket.get("verification_conflict"):
            return f"{record_text(ticket['id'])} 验证记录冲突"
    for phase, label in (("failed", "失败"), ("blocked", "阻塞")):
        entries = metrics.execution_tickets(item, phase)
        if entries:
            entry = entries[0]
            return f"{record_text(entry.get('id'))} {label} {record_text(entry.get('note'))}"
        for ticket in item.get("tickets") or []:
            if metrics.ticket_phase(ticket, item) == phase:
                return f"{record_text(ticket.get('id'))} {label} {record_text(ticket.get('implementation_note'))}"
        if implementation.get("status") == phase:
            return f"执行{label}"
    return "未记录"


def record_time(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else "未记录"


HANDOFF_EVENTS = {
    "verification_pass": ("验证", "验证通过"),
    "verification_failure": ("验证", "验证失败"),
    "verification_retry": ("验证", "验证重试"),
    "report_confirmed": ("确认", "报告已确认"),
    "report_rejected": ("确认", "报告已拒绝"),
    "awaiting_confirmation": ("确认", "等待确认"),
}


def _size(spans: Line) -> int:
    return sum(display_width(span.text) for span in spans)


def _field(text: object, width: int, style: str = "plain") -> Line:
    return clip_spans([Span(truncate_text(text, width), style)], width)


def _pair(left: Line, right: Line, width: int) -> Line:
    return clip_spans(left, max(0, width - _size(right))) + right


def _tag(label: str, tone: str, key: str = "") -> Line:
    spans = [Span("┤", tone)]
    if key:
        spans.append(Span(key, "red" if key[0].isdigit() else tone))
    spans.extend([Span(sanitize(label), "bold"), Span("├", tone)])
    return spans


def _edge(width: int, tone: str, left: Line, right: Line, bottom: bool = False) -> Line:
    start, end = "╰╯" if bottom else "╭╮"
    room = width - 5 - _size(right)
    if _size(left) > room:
        left = clip_spans(left, room)
    fill = "─" * (width - 4 - _size(left) - _size(right))
    return [Span(start + "─", tone), *left, Span(fill, tone), *right, Span("─" + end, tone)]


def _panel(width: int, height: int, tone: str, body: list[Line],
           title: Line, extra: Line, footer: Line, tail: Line) -> list[Line]:
    rows = [_edge(width, tone, title, extra)]
    for i in range(height - 2):
        line = body[i] if i < len(body) else []
        rows.append([Span("│ ", tone), *clip_spans(line, width - 4), Span(" │", tone)])
    rows.append(_edge(width, tone, footer, tail, bottom=True))
    return rows


def _meter(length: int, used: int, total: int, colors: tuple[str, ...]) -> Line:
    filled = min(length, max(0, round(length * used / total))) if total else 0
    return [
        Span("■", colors[i * len(colors) // length]) if i < filled else Span("▪", "divider")
        for i in range(length)
    ]


def _trace(values: list[int], width: int, height: int, scale: int, above: bool) -> list[Line]:
    """Two samples per Braille cell. Keep peaks when the history exceeds the plot."""
    dots = 2 * width
    levels = []
    for i in range(dots):
        if len(values) == 1:
            level = values[0] if i in (width, width + 1) else 0
        elif len(values) > dots:
            level = max(values[i * len(values) // dots:(i + 1) * len(values) // dots])
        else:
            pos = i * (len(values) - 1) / (dots - 1)
            a = int(pos)
            level = values[a] + (values[min(a + 1, len(values) - 1)] - values[a]) * (pos - a)
        levels.append(round(level * height * 4 / scale))

    colors = ("dev_low", "green", "dev_high", "yellow") if above else (
        "check_low", "check", "area_flow", "check_high"
    )
    # Unicode Braille dots 7 and 8 are the bottom row.
    masks = (64, 4, 2, 1) if above else (1, 2, 4, 64)
    rows = []
    for row in range(height):
        chars = []
        for x in range(0, dots, 2):
            bits = 0
            for k, mask in enumerate(masks):
                if levels[x] > row * 4 + k:
                    bits |= mask
                if levels[x + 1] > row * 4 + k:
                    bits |= 128 if mask == 64 else mask << 3
            chars.append(chr(0x2800 + bits) if bits else " ")
        rows.append([Span("".join(chars), colors[round(row * (len(colors) - 1) / (height - 1))])])
    return rows[::-1] if above else rows


def _chart(samples: list[metrics.TicketTiming], width: int, height: int) -> tuple[list[Line], str]:
    if not samples:
        return ([[]] * ((height - 2) // 2) + [
            [Span("暂无完整耗时记录", "muted")],
            [Span("完成验证后按时间顺序显示", "muted")],
        ], "等待记录")
    samples.sort(key=lambda sample: sample.finished)
    peak = max(max(t.implementation, t.verification) for t in samples)
    scale = max(60, ((peak + 59) // 60) * 60)
    rows = []
    half = height // 2
    for above, label, totals, style in (
        (True, "▲ 实施", [t.implementation for t in samples], "green"),
        (False, "▼ 验证", [t.verification for t in samples], "check"),
    ):
        plot = _trace(totals, width - 10, half, scale, above)
        total = sum(totals)
        value = f"{total // 3600}h {total // 60 % 60:02d}m" if total >= 3600 else _clock(total)
        axis = [[Span(label, style)], [Span(value, "bold")]]
        pad = [[]] * (half - 2)
        axis = axis + pad if above else pad + axis
        rows.extend(clip_spans(a, 10) + line for a, line in zip(axis, plot, strict=True))
    if height % 2:
        axis = [Span("完成顺序  ", "muted")]
        previous = None
        for i, sample in enumerate(samples):
            day = sample.finished.date()
            if day == previous:
                continue
            previous = day
            x = 10 + round(i * (width - 15) / max(1, len(samples) - 1))
            if x >= _size(axis) and (not i or x + 6 <= width - 5 or day == samples[-1].finished.date()):
                axis.append(Span(" " * (x - _size(axis)) + day.strftime("%m/%d"), "muted"))
        rows.append(axis)
    return rows, f"{len(samples)} 张 · 0–{scale // 60} 分钟"


def _progress(label: str, done: int, total: int, width: int, tone: str) -> Line:
    value = f"{done}/{total}" if total else "—"
    percent = f"{done * 100 // total}%" if total else "—"
    text = f"{label} {value}"
    field = max(18, display_width(text) + 1)
    size = max(0, width - field - 6)
    filled = min(size, max(0, size * done // total)) if total else 0
    return [
        *_field(text, field, "bold"),
        Span("━" * filled, tone),
        Span("─" * (size - filled), "divider"),
        Span(percent.rjust(6), tone if total else "muted"),
    ]


def _review_summary(items: list[dict], width: int) -> Line:
    phases = Counter(metrics.ticket_phase(t, w) for w in items if metrics.uses_implementation(w)
                     for t in metrics.workspace_tickets(w))
    results = Counter()
    for item in items:
        results.update(metrics.specialist_results(item))
    total = results.total()
    value = f"{results['passed']}/{total}" if total else "未记录"
    reviews = [Span("专项审查 " + value, "check" if total else "muted")]
    if results["failed"]:
        reviews.append(Span(f"  失败 {results['failed']}", "error"))
    active = [
        Span(f"实施中 {phases['in-progress']}", "green" if phases["in-progress"] else "muted"),
        Span(f"   验证中 {phases['verifying']}", "check" if phases["verifying"] else "muted"),
    ]
    return _pair(active, reviews, width)


def _summary(items: list[dict], width: int, height: int, now: object) -> list[Line]:
    progress = [metrics.implementation_progress(w) or (0, len(metrics.workspace_tickets(w)))
                for w in items]
    completed = sum(metrics.delivery_label(w, now) == "已完成" for w in items)
    integrated = sum((w.get("implementation") or {}).get("integration") == "passed" for w in items)
    rows = [
        _progress("工作区完成", completed, len(items), width, "green"),
        _progress("工单验证", sum(a for a, _ in progress), sum(b for _, b in progress), width, "check"),
        _progress("集成验收", integrated, len(items), width, "area_flow"),
    ]
    if height >= 8:
        rows.append([])
    rows.append(_review_summary(items, width))
    if height >= 7:
        rows.append([Span("─" * width, "border")])
    blocker = metrics.dashboard_blocker(items)
    if blocker:
        reason = problem(blocker)
        if reason == "Integration failed after all tickets were verified":
            reason = "工单已全部验证，集成失败"
        owner = record_text(blocker.get("slug"))
        warning = [Span("! 当前阻塞 ", "error")]
        if height >= 9:
            rows.append(warning + _field(owner, width - 11, "bold"))
            rows.append(_field("  " + reason, width, "red"))
        else:
            key = truncate_text(owner, max(12, width // 3))
            rows.append(warning + [Span(key + " · ", "bold")]
                        + _field(reason, width - _size(warning) - display_width(key) - 3, "red"))
    else:
        rows.append([Span("✓ 当前阻塞 暂无", "green")])
    source = blocker or next((w for w in items if next_action(w)), None)
    action = next_action(source) if source else None
    if completed == len(items) and not blocker:
        rows.append([Span("  所有工作区已完成交付", "green")])
    elif action and source and not blocker:
        rows.append(_field(f"  下一步 {record_text(action)} · {record_text(source.get('slug'))}", width))
    else:
        rows.append(_field("  下一步 " + record_text(action), width, "plain" if action else "muted"))
    return rows


def _top(data: dict, items: list[dict], samples: list[metrics.TicketTiming],
         width: int, height: int, now: object) -> list[Line]:
    left = min(width - 32, width * 62 // 100)
    right = width - left
    latest = max(filter(None, (metrics.parse_time(w.get("updated_at")) for w in items)), default=None)
    stamp = record_time(latest) + (" UTC" if latest else "")
    if left >= 54 or not latest:
        stamp = "记录更新 " + stamp
    tone = "area_timeline"
    heading = [Span(" SEK ", "title"), Span("· 交付进度 ", "bold")]
    name = Path(record_text(data.get("project"))).name if data.get("project") else ""
    room = left - _size(heading) - display_width(stamp) - 10
    if name and name.lower() != "sek" and room >= 6:
        heading.append(Span(truncate_text(name, room) + " ", "accent"))
    actions = _tag("审查", tone, "c ") + _tag("PR", tone, "p ")
    stats = _panel(left, height, tone, _summary(items, left - 4, height - 2, now),
                   heading, _tag(stamp, tone), actions, _tag("定位阻塞", tone, "Home "))

    goal = record_text(data.get("project_goal"))
    version = record_text(data.get("project_version"))
    meta = not samples or data.get("project_goal") or data.get("project_version")
    rows, axis = _chart(samples, right - 4, height - (4 if meta else 2))
    if meta:
        rows = [_field(f"项目目标 {goal}", right - 4, "bold"),
                _field(f"当前版本 {version}", right - 4, "muted")] + rows
    attempts = [t["implementation_attempts"] for w in items for t in metrics.workspace_tickets(w)
                if t.get("implementation") == "verified" and type(t.get("implementation_attempts")) is int]
    legend = _tag(axis, tone)
    retry = _tag(f"无重试 {attempts.count(0)}/{len(attempts)}", tone) if attempts else []
    help_keys = _tag("帮助", tone, "? ") + _tag("退出", tone, "q ")
    chart = _panel(right, height, tone, rows, [Span(" 工单耗时 ", "bold")], help_keys,
                   legend, retry if _size(legend + retry) + 5 <= right else [])
    return [a + b for a, b in zip(stats, chart, strict=True)]


def _window(count: int, index: int, slots: int) -> range:
    first = max(0, min(index - slots // 2, count - slots))
    return range(first, min(first + slots, count))


def _workspaces(items: list[dict], active: int, width: int, height: int,
                focused: bool, now: object) -> list[Line]:
    tone = "area_workspaces"
    inner = width - 4
    slots = (height - 2) // 2
    rows: list[Line] = []
    for index in _window(len(items), active, slots):
        item = items[index]
        current = index == active
        label = metrics.delivery_label(item, now)
        if label != "集成失败" and metrics.specialist_results(item)["failed"]:
            label = "审查失败"
        count = metrics.implementation_progress(item)
        if count is None:
            done, total = metrics.stage_counts(item)
            progress = f"阶段 {done}/{total}"
        else:
            done, total = count
            progress = f"{done}/{total}"
        stamp = metrics.parse_time(item.get("updated_at"))
        name = re.sub(r"^Requirement REQ-\d+[:：]\s*", "", record_text(item.get("title")))
        marker = "▸ " if current else "  "
        head = _field(marker + name, inner - display_width(progress) - 1, "bold" if current else "plain")
        head += [Span(" " + progress, "green" if label == "已完成" else "bold")]
        if current and focused:
            head = [Span("".join(s.text for s in head), "monitor_focus")]
        rows.append(head)
        if label in ("集成失败", "审查失败", "需关注", "记录无效"):
            glyph, style = "!", "error"
        elif label == "已完成":
            glyph, style = "✓", "green"
        elif label == "待确认":
            glyph, style = "◐", "yellow"
        else:
            glyph, style = "○", "check"
        date = stamp.strftime("%m-%d %H:%M" if inner >= 31 else "%H:%M") if stamp else "未记录"
        status = _field(f"{glyph} {label}", 10, style)
        size = inner - _size(status) - display_width(date) - 6
        rows.append([Span("  "), *_meter(size, done, total, ("check",)),
                     Span("  " + date + "  ", "muted"), *status])
    return _panel(width, height, tone, rows, _tag("工作区", tone),
                  _tag(f"{len(items)} 项", tone), _tag("切换", tone, "Tab "), _tag("更新 UTC", tone))


def _activity(events: list[dict], width: int, height: int, title: str) -> list[Line]:
    tone = "area_workspaces"
    inner = width - 4
    # Keep one entry of each kind even on a two-row activity panel.
    chosen = []
    for category in ("验证", "确认"):
        first = next((e for e in events if HANDOFF_EVENTS[e["event_type"]][0] == category), None)
        if first:
            chosen.append(first)
    slots = height - 2
    latest_pass = next((e for e in events if e["event_type"] == "verification_pass"), None)
    commit = latest_pass["commit"] if latest_pass else ""
    if slots >= 9 and commit:
        slots -= 2
    else:
        commit = ""
    for event in events:
        if len(chosen) >= min(5, slots):
            break
        if event not in chosen:
            chosen.append(event)
    rows: list[Line] = []
    grouped = len({e["workspace"] for e in chosen}) == 1 and slots >= 3
    if grouped:
        chosen = chosen[:slots - 1]
    chosen.sort(key=lambda e: e["timestamp"], reverse=True)
    if grouped:
        rows.append(_field(chosen[0]["workspace"], inner, "bold"))
        if slots > len(chosen) + 1:
            rows.append([])
    same_day = len({e["timestamp"].date() for e in chosen}) == 1
    for event in chosen:
        kind = event["event_type"]
        label = HANDOFF_EVENTS[kind][1]
        style = {"report_confirmed": "green", "verification_pass": "check"}.get(kind, "yellow")
        if kind in ("verification_failure", "report_rejected"):
            style = "red"
        stamp = event["timestamp"].strftime("%H:%M" if same_day else "%m-%d %H:%M")
        key = sanitize(event["ticket"])
        fields = [Span(stamp + " ", "muted")]
        if grouped:
            if inner >= 32:
                fields.extend([Span(" ●  ", style), Span(label)])
            else:
                fields.append(Span(label, style))
            rows.append(_pair(fields, [Span(key, style)], inner))
        else:
            fields.append(Span(label, style))
            if key:
                fields.append(Span(" " + key, "check"))
            fields += _field(" " + record_text(event["workspace"]), inner - _size(fields), "muted")
            rows.append(fields)
    if commit:
        rows += [[], _pair([Span("最近一次工单验证", "muted")], [Span(commit, "check")], inner)]
    if not chosen:
        rows.append([Span("暂无验证或确认记录", "muted")])
    date = chosen[0]["timestamp"].strftime("%m/%d") if same_day else ""
    return _panel(width, height, tone, rows, _tag(title, tone),
                  _tag(date, tone) if date else [], [], _tag("UTC", tone))


def _clock(seconds: int) -> str:
    if seconds >= 6000:
        return f"{seconds // 3600}h{seconds // 60 % 60:02d}"
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _rail(item: dict, width: int, selected_stage: str | None) -> list[Line]:
    labels = ("需求", "方案", "规格", "工单", "终检", "实施", "验证")
    statuses = workflow.stage_statuses(item)
    line = []
    for i, (key, label) in enumerate(zip(workflow.STAGES, labels, strict=True)):
        glyph, style = stage_glyph(statuses[key])
        if i:
            gap = round(i * (width - 6) / 6) - _size(line)
            line.append(Span("─".center(gap) if gap >= 3 else " " * gap, "border"))
        line.append(Span(glyph + " " + label, style))
    current = workflow.delivery_stage(item)
    selected = selected_stage if selected_stage in workflow.STAGES else current
    glyph, style = stage_glyph(statuses[selected])
    position = _pair(
        [Span("工作区实际 " + workflow.STAGE_LABELS[current], "bold")],
        [Span("←→ 浏览 " + workflow.STAGE_LABELS[selected], "accent"), Span(" " + glyph, style)],
        width,
    )
    return [line, position]


_REPORT_LABELS = {"generated": "报告已生成", "conflict": "报告冲突", "unavailable": "报告不可用"}
_CONFIRM_LABELS = {"not-entered": "确认未进入", "awaiting": "等待确认", "confirmed": "已确认"}


def next_action(item: dict) -> str | None:
    if not item.get("selected_feature"):
        action = (item.get("implementation") or {}).get("integration_next")
        if action:
            return action
    return (metrics.execution_summary(item) or {}).get("next")


def _overview(item: dict, tickets: list[dict], width: int) -> list[Line]:
    feature = item.get("selected_feature")
    progress = metrics.implementation_progress(item)
    if feature or progress is None:
        progress = sum(metrics.ticket_phase(t, item) == "verified" for t in tickets), len(tickets)
    implementation = item.get("implementation") or {}
    integration = implementation.get("integration")
    result = {"passed": "集成通过", "failed": "集成失败"}.get(integration, "集成未记录")
    goal = "目标 " + record_text(item.get("goal"))
    if feature:
        goal = ("目标 " + record_text(feature["goal"])) if feature.get("goal") else "工作区" + goal
        result = "工作区" + result
    report = implementation.get("report")
    tone = {"failed": "error", "passed": "green"}.get(integration, "muted")
    outcome = [Span(result, tone)]
    if report:
        confirmation = _CONFIRM_LABELS.get(implementation.get("confirmation"), "确认未记录")
        outcome += [Span(" " + _REPORT_LABELS[report], "muted" if report == "generated" else "red"),
                    Span(" " + confirmation, "green" if confirmation == "已确认" else "muted")]
    reason = problem(item)
    next_id = next_action(item)
    summary = [
        _field(goal, width),
        _pair([Span(f"已验证 {progress[0]}/{progress[1]}", "bold")], outcome, width),
    ]
    if not feature and reason == "未记录" and metrics.delivery_label(item) == "已完成":
        return summary + [[Span("✓ 交付完成", "green")], [Span("─" * width, "border")]]
    return summary + [
        _field("阻塞 " + reason, width, "muted" if reason == "未记录" else "yellow"),
        _field("下一步 " + record_text(next_id), width, "plain" if next_id else "muted"),
    ]


_PHASES = {
    "in-progress": "实施中", "verifying": "验证中", "pending": "待办",
    "failed": "失败", "blocked": "阻塞", "verified": "已验证", "done": "已勾选",
}


def _phase(ticket: dict, workspace: dict) -> Span:
    if ticket.get("verification_conflict"):
        return Span("! 记录冲突", "error")
    phase = metrics.ticket_phase(ticket, workspace)
    glyph, color = stage_glyph(phase)
    name = "规划中" if phase == "in-progress" and not metrics.uses_implementation(workspace) else _PHASES.get(phase, "未知")
    return Span(f"{glyph} {name}", color)


def _table(item: dict, tickets: list[dict], times: dict[str, metrics.TicketTiming],
           width: int, slots: int, index: int, focus: bool) -> list[Line]:
    retry = width >= 63
    meter = min(16, width - 52) if times and retry else 0
    id_width = min(12, max(4, max(display_width(sanitize(t["id"])) for t in tickets))) + 2
    name = width - id_width - meter - (23 if retry else 17)
    header = _field("编号", id_width, "muted") + _field("标题", name, "muted")
    header += _field("状态", 10, "muted")
    if meter:
        header += _field("实施", meter - 4, "green") + [Span("验证", "check")]
    header.append(Span("   耗时" + ("  重试" if retry else ""), "muted"))
    lines = [header]
    peak = max((t.total for t in times.values()), default=0)
    for i in _window(len(tickets), index, slots):
        ticket = tickets[i]
        timing = times.get(ticket["id"])
        line = _field(ticket["id"], id_width, "area_flow") + _field(ticket.get("title"), name - 1)
        line.append(Span(" "))
        line += clip_spans([_phase(ticket, item)], 10)
        if timing:
            used = round(meter * timing.total / peak) if peak else 0
            dev = round(meter * timing.implementation / peak) if peak else 0
            line += [Span("■" * dev, "green"), Span("■" * (used - dev), "check"),
                     Span("·" * (meter - used), "border"), Span(_clock(timing.total).rjust(7), "bold")]
        else:
            line.append(Span(" " * meter + "      —", "muted"))
        if retry:
            attempts = ticket.get("implementation_attempts")
            label = str(attempts or "·") if type(attempts) is int else "—"
            line.append(Span(label.rjust(6), "yellow" if attempts else "muted"))
        if focus and i == index:
            line = [Span(s.text, {"green": "focus_dev", "check": "focus_check"}.get(s.style, "monitor_focus"))
                    for s in line]
        lines.append(line)
    return lines


def _goals(ticket: dict, checks: str) -> list[str]:
    """Show cited goals first without inferring a verdict from the plan."""
    criteria = ticket.get("acceptance_criteria")
    if not criteria:
        return ["计划范围 " + record_text(ticket.get("scope"))]
    cited = set(re.findall(r"(?<![A-Za-z0-9_])AC-\d+(?![A-Za-z0-9_])", record_text(checks)))
    ordered = sorted(criteria, key=lambda line: line.partition(" ")[0] not in cited)
    return ["验收目标 " + record_text(line) for line in ordered]


def _check_preview(ticket: dict, width: int) -> list[Line]:
    if ticket.get("implementation") not in ("verified", "failed", "verifying"):
        return []
    latest = workflow.ticket_verifications(ticket)[-1]
    label = "记录冲突" if latest.status == "记录冲突" else record_text(latest.checks)
    tone = "error" if latest.status in ("失败", "记录冲突") else "check"
    hint = [Span("  e 验证详情", "accent")]
    return [_field("实际检查 " + label, width - _size(hint), tone) + hint,
            _field(_goals(ticket, latest.checks)[0], width, "muted")]


def _details(item: dict, ticket: dict, timing: metrics.TicketTiming | None,
             width: int, height: int) -> list[Line]:
    key = record_text(ticket["id"])
    commit = sanitize(ticket.get("implementation_commit"))[:7]
    phase = _phase(ticket, item)
    dep = "依赖 " + (", ".join(sanitize(d) for d in ticket.get("blocked_by") or []) or "无")
    if height < 8:
        heading = [Span(key + "  ", "accent"), phase, Span("  " + commit, "muted")]
        rows = [_pair(heading, [Span(truncate_text(dep, 15), "muted")], width),
                _field(ticket.get("title"), width, "bold")]
        if timing:
            times = [Span(f"实施 {_clock(timing.implementation)}   ", "green"),
                     Span(f"验证 {_clock(timing.verification)}", "check")]
            attempts = ticket.get("implementation_attempts")
            if type(attempts) is int:
                times = _pair(times, [Span(f"重试 {attempts} 次", "muted")], width)
            rows.append(times)
        else:
            rows.append(_field(ticket.get("scope") or "暂无完整耗时记录", width, "muted"))
        rows.extend(_check_preview(ticket, width)[:1])
        return rows
    tone = "border"
    inner = width - 4
    timestamp = timing.finished.strftime("%m-%d %H:%M") if timing else ""
    rows = [_pair(_field(ticket.get("title"), inner - 12, "bold"), [Span(timestamp, "muted")], inner), []]
    for label, role, value, colors in (
        ("实施", "implemented_by", timing.implementation if timing else None, ("dev_low", "green")),
        ("验证", "verified_by", timing.verification if timing else None, ("check_low", "check")),
    ):
        actor = record_text(ticket.get(role)).split(" / ")[0]
        line = [Span(label + "  ", colors[-1]), *_field(actor, 17)]
        if value is not None:
            line += _meter(inner - 31, value, timing.total, colors) + [Span(_clock(value).rjust(8), "bold")]
        else:
            line.append(Span("—", "muted"))
        rows.append(line)
    preview = _check_preview(ticket, inner)
    if preview:
        rows[1] = preview[1]
    rows += [preview[0] if preview else [], _pair(_field(dep, inner - 20, "muted"),
                       [Span("累计耗时  " + (_clock(timing.total) if timing else "—"), "bold")], inner)]
    return _panel(width, height, tone, rows, _tag(truncate_text(key, 12), tone) + _tag(phase.text, tone),
                  _tag(commit, tone) if commit else [], [], [])


def _tabs(active: str, width: int) -> Line:
    labels = [
        Span(f"[{label}]" if key == active else f" {label} ",
             "tab_active" if key == active else "tab")
        for key, label in metrics.DETAIL_TABS.items()
    ]
    return _pair(labels, [Span("v 角色  [ ] 切页", "muted")], width)


def _review_row(role: workflow.Role, width: int, selected: bool, focused: bool) -> Line:
    glyph, tone = {
        "失败": ("!", "error"), "记录冲突": ("!", "error"), "通过": ("✓", "green"),
        "验证中": ("◐", "check"),
    }.get(role.status, ("○", "muted"))
    actor_width = min(24, width // 4)
    marker = "▸ " if selected else "  "
    name = _field(marker + role.label, width - actor_width - 11, "bold" if selected else "plain")
    actor = _field(record_text(role.actor).split(" / ")[0], actor_width - 1, "muted")
    verdict = _field(f"{glyph} {record_text(role.status)}", 10, tone)
    line = name + [Span(" ")] + actor + [Span(" ")] + verdict
    if focused and selected:
        return [Span("".join(s.text for s in line), "monitor_focus")]
    return line


def _roles(roles: list[workflow.Role], index: int, page: int, width: int, height: int,
           focused: bool, reviewing: bool, tickets: list[dict]) -> tuple[list[Line], Line]:
    if not roles:
        return [[Span("暂无工单角色", "muted")]], []
    index = min(index, len(roles) - 1)
    current = roles[index]
    matches = [t for t in tickets if t["id"] == current.verification_ticket] if reviewing else []
    ticket = matches[0] if len(matches) == 1 else None
    rows = []
    if reviewing and height >= 7:
        actor_width = min(24, width // 4)
        rows.append(_field("  审查记录", width - actor_width - 10, "check")
                    + _field("审查人", actor_width, "check") + [Span("结果", "check")])
    slots = min(len(roles), max(1, (height - len(rows)) // (3 if ticket else 2)))
    for i in _window(len(roles), index, slots):
        role = roles[i]
        if reviewing:
            rows.append(_review_row(role, width, index == i, focused))
        else:
            marker = "▸ " if index == i else "  "
            style = "monitor_focus" if focused and index == i else "plain"
            rows.append(_field(f"{marker}{role.label}  {role.duty}", width, style))
    actor = "执行者 " + record_text(current.actor)
    result = "状态 " + record_text(current.status)
    if reviewing and height - len(rows) >= 6:
        rows.append([Span("─" * width, "border")])
    rows.append(_pair(_field(actor, width - display_width(result) - 1, "bold"),
                      [Span(result, "error" if current.status in ("失败", "记录冲突") else "accent")], width))
    details = "检查 " + record_text(current.checks)
    responsibility = current.label + "  " + current.duty
    if ticket:
        subject = f"验证对象 {current.verification_ticket} {record_text(ticket.get('title'))}"
        rows.append(_field(subject, width, "bold"))
        details = "实际检查 " + record_text(current.checks)
    elif reviewing:
        available = width - min(24, width // 4) - 13
        duty = current.duty if display_width(current.label) <= available else responsibility
        if height - len(rows) >= 2 and display_width("职责 " + duty) <= width:
            rows.append(_field("职责 " + duty, width, "muted"))
        else:
            details += "  职责 " + duty
    elif display_width(responsibility) > width - 2:
        details += "  职责 " + responsibility
    if display_width(actor + " " + result) > width:
        details += "  " + actor
    checks = [Span(line) for line in wrap_display(details, width, max_lines=512)]
    if ticket:
        previous = roles[index - 1] if index > 0 else None
        if (previous and previous.verification_ticket == current.verification_ticket
                and previous.status == "失败" and previous.checks and current.status != "记录冲突"):
            prior = "上轮失败 " + record_text(previous.checks)
            checks.extend(Span(line, "yellow") for line in wrap_display(prior, width, max_lines=3))
        if display_width(subject) > width:
            checks.extend(Span(line, "bold") for line in wrap_display(subject, width, max_lines=512))
        for goal in _goals(ticket, current.checks):
            # Keep a Chinese description beside its ID even without word spaces.
            prefix, _, text = goal.partition(" ")
            if re.match(r"AC-\d+ ", text):
                ac, _, text = text.partition(" ")
                prefix += " " + ac
            lines = wrap_display(text, width - display_width(prefix) - 1, max_lines=512)
            checks.append(Span(prefix + " " + lines[0], "check"))
            checks.extend(Span("  " + line, "check") for line in lines[1:])
    room = max(1, height - len(rows))
    pages = (len(checks) + room - 1) // room
    start = page % pages * room
    rows.extend([line] for line in checks[start:start + room])
    tail = _tag(f"{index + 1} / {len(roles)}", "area_flow")
    if focused and pages > 1:
        tail += _tag(f"检查 {page % pages + 1}/{pages}", "area_flow", "Enter ")
    return rows, tail


def _documents(item: dict, rows: list[Line], index: int, width: int, height: int,
               *, focused: bool = True) -> Line:
    paths = metrics.workspace_documents(item)
    rows.append(_field(".sek/planning/" + record_text(item.get("slug")) + "/", width, "accent"))
    if not paths:
        rows.append([Span("暂无文档", "muted")])
        return []
    index = min(index, len(paths) - 1)
    for i in _window(len(paths), index, height - len(rows)):
        path = paths[i]
        shared = path in metrics.SHARED_DOCUMENTS
        prefix = "工作区  " if shared and item.get("selected_feature") else ""
        rows.append(_field(prefix + path, width, "monitor_focus" if focused and i == index else "plain"))
    return _tag(f"{index + 1} / {len(paths)}", "area_flow")


def _history(item: dict, rows: list[Line], index: int, width: int, height: int) -> Line:
    events = metrics.activity_events(item)
    if not events:
        rows.append([Span("暂无动态", "muted")])
        return []
    index = min(index, len(events) - 1)
    for i in _window(len(events), index, (height - len(rows)) // 2):
        time, event = events[i]
        stamp = time.strftime("%m-%d %H:%M:%S") if time else "时间未记录"
        ticket = record_text(event.get("ticket") or event.get("feature") or "工作区")
        kind = record_text(event.get("type"))
        label = HANDOFF_EVENTS[kind][1] if kind in HANDOFF_EVENTS else {
            "workspace_start": "工作区启动", "workspace_resume": "工作区恢复",
            "ticket_start": "开始实施", "verification_start": "开始验证",
            "ticket_block": "工单阻塞", "ticket_pending_reset": "重置为待办",
        }.get(kind, kind)
        rows.append(_field(f"{stamp}  {ticket}  {label}", width,
                           "monitor_focus" if i == index else "plain"))
        note = record_text(event.get("note") or event.get("commit"))
        rows.append(_field("  " + note, width, "muted"))
    return _tag(f"UTC  {index + 1} / {len(events)}", "area_flow")


def _stage_reason(stage: dict) -> str:
    for source, key in ((stage.get("verification"), "problems"), (stage, "checks"),
                        (stage.get("approval"), "problems")):
        reasons = source.get(key) if isinstance(source, dict) else None
        if isinstance(reasons, list):
            for reason in reasons:
                if isinstance(reason, str) and reason.strip():
                    return record_text(reason)
    return "未记录"


def _verification(workspace: dict, item: dict, tickets: list[dict], width: int) -> list[Line]:
    rows = [_overview(item, tickets, width)[1]]
    implementation = workspace.get("implementation") or {}
    if implementation.get("integration") == "failed":
        attention = workspace.get("attention") or {}
        reason = attention.get("message") if attention.get("kind") == "integration" else None
        if reason == "Integration failed after all tickets were verified":
            reason = None
        if implementation.get("report"):
            reason = problem(workspace)
        rows.append(_field("工作区集成原因 " + record_text(reason), width, "red"))
    if implementation.get("integration_next"):
        prefix = "工作区" if item.get("selected_feature") else ""
        rows.append(_field(prefix + "下一步 " + record_text(implementation["integration_next"]), width))
    local = _ticket_problem(item, {})
    if local != "未记录":
        rows.append(_field(local, width, "yellow"))
    if len(rows) < 3:
        rows.append([Span("工作区阶段", "bold")])
    stages = {s["id"]: s for s in workspace.get("stages") or []
              if isinstance(s, dict) and isinstance(s.get("id"), str)}
    for key, status in workflow.stage_statuses(workspace).items():
        stage = stages.get(key, {})
        glyph, tone = stage_glyph(status)
        label = {
            "verified": "已验证", "approved": "已通过", "needs-attention": "需关注",
            "in-progress": "进行中", "pending": "待处理", "awaiting-approval": "待确认",
            "failed": "失败", "blocked": "阻塞",
        }.get(status, "未记录")
        if not stage and (key not in ("implement", "verify") or not implementation):
            label = "未记录"
        reason = ""
        if stage and status in ("needs-attention", "failed", "blocked"):
            reason = "  " + _stage_reason(stage)
        rows.append(_field(workflow.STAGE_LABELS[key], 13) + _field(
            f"{glyph} {label}{reason}", width - 13, tone))
    return rows


_PR_STATES = {"open": "开放", "draft": "草稿", "closed": "已关闭", "merged": "已合并"}
_PR_REVIEWS = {
    "none": ("暂无结论", "muted"), "pending": ("等待审查", "yellow"),
    "changes_requested": ("要求修改", "error"), "approved": ("已有批准", "green"),
}
_CHECK_STATES = {
    "failed": ("! 失败", "error"), "pending": ("◐ 进行中", "yellow"),
    "skipped": ("○ 跳过", "muted"), "passed": ("✓ 通过", "green"),
}


def _ci_summary(checks: tuple[tuple[str, str], ...]) -> Span:
    if not checks:
        return Span("CI 无记录", "muted")
    counts = Counter(state for _, state in checks)
    ratio = f"{counts['passed']}/{len(checks)}"
    for state in ("failed", "pending", "skipped"):
        if counts[state]:
            label, tone = _CHECK_STATES[state]
            return Span(f"CI {ratio} {label}", tone)
    return Span(f"CI {ratio} ✓", "green")


def _pull_summary(view: PullView, width: int) -> Line:
    row = [Span(f"PR #{view.number}  " if view.number else "GitHub  ", "bold")]
    pull = view.pull
    if pull is None:
        row.append(Span(view.message, "yellow"))
    else:
        row += [Span(_PR_STATES[pull.state] + "  ", "check"), _ci_summary(pull.checks)]
        review, tone = _PR_REVIEWS[pull.review]
        if width >= 66:
            row.append(Span("  " + pull.sha[:7], "muted"))
        available = width - _size(row) - 9
        if pull.security_required and pull.review != "changes_requested":
            review = "需人工安全审查" if available >= 14 else "需安全审查"
            tone = "yellow"
        if available >= display_width(review):
            row.append(Span("  " + review, tone))
    return _pair(row, [Span(" p 详情", "accent")], width)


def _identity(actor: object) -> str:
    name = record_text(actor).partition(" / ")[0].strip().casefold()
    return "" if name in ("未记录", "已隐藏", "unknown", "—") else name


def _independent_pass(ticket: dict) -> bool:
    latest = workflow.ticket_verifications(ticket)[-1]
    if latest.status != "通过":
        return False
    attempt = (ticket.get("verification_attempts") or [{}])[-1]
    if "implementer" in attempt or "verifier" in attempt:
        builder, verifier = attempt.get("implementer"), attempt.get("verifier")
    else:
        # Legacy labels without a separator may be a model name alone.
        builder, verifier = ticket.get("implemented_by") or "", latest.actor
        if " / " not in builder or " / " not in verifier:
            return False
    names = {_identity(builder), _identity(verifier)}
    return len(names) == 2 and "" not in names


def _local_delivery(item: dict, width: int) -> list[Line]:
    progress = metrics.implementation_progress(item)
    if not progress:
        return [[Span("本地实施尚无记录", "muted")]]
    implementation = item["implementation"]
    tickets = metrics.workspace_tickets(item)
    total = progress[1]
    built = independent = 0
    for ticket in tickets:
        phase = metrics.ticket_phase(ticket, item)
        built += phase in ("verifying", "verified")
        independent += phase == "verified" and _independent_pass(ticket)
    rows = [_progress("开发完成", built, total, width, "green"),
            _progress("独立验证", independent, total, width, "check")]
    result, tone = {
        "passed": ("✓ 通过", "green"), "failed": ("! 失败", "red"), "pending": ("◐ 待验收", "yellow"),
    }.get(implementation.get("integration"), ("未记录", "muted"))
    if implementation.get("report") in ("conflict", "unavailable"):
        result, tone = _REPORT_LABELS[implementation["report"]], "red"
    elif implementation.get("integration") == "passed":
        # Quote only an explicit full-suite result from the local report.
        checks = sanitize(implementation.get("integration_checks"))
        match = re.search(r"(?:^|  )通过 ((?:[a-f0-9]{7,40} )?全量 \d+ 项通过)", checks)
        if match:
            result = "✓ " + match[1]
    confirmation = _CONFIRM_LABELS.get(implementation.get("confirmation"), "确认未记录")
    rows.append(_pair([Span("集成验收  "), Span(result, tone)], [Span(confirmation, "muted")], width))
    return rows


def _pull_panel(item: dict, view: PullView | None, index: int, width: int, height: int) -> list[Line]:
    tone = "area_flow"
    inner = width - 4
    number = f" #{view.number}" if view and view.number else ""
    title = _tag("GitHub PR" + number, tone)
    extra = _tag(truncate_text(item["slug"], inner - _size(title) - 4), tone)
    footer = _tag("概览", tone, "Esc ") + _tag("刷新", tone, "r ")
    roomy = height >= 21
    rows = [[Span("本地交付", "bold")], []] if roomy else []
    rows += _local_delivery(item, inner)
    if roomy:
        rows.append([])
    rows.append([Span("─" * inner, "border")])
    tail = []
    if not view or not view.pull:
        rows.append([Span(view.message if view else "当前工作区未关联 PR", "yellow")])
        rows.append([Span("输入 :pr 编号 选择当前仓库的 PR", "muted")])
    else:
        pull = view.pull
        review, style = _PR_REVIEWS[pull.review]
        merged = pull.state == "merged"
        stamp = view.requested_at.strftime("%H:%M UTC") if view.requested_at else ""
        if roomy:
            rows.append([])
        rows += [
            _pair([Span(truncate_text(view.repository, inner - 20), "bold")],
                  [Span(_PR_STATES[pull.state] + " · " + pull.sha[:7], "check")], inner),
            [Span("合并状态  "), Span("✓ 已合并" if merged else "○ 尚未合并", "green" if merged else "muted")],
            [Span("PR 审查   "), Span(review, style)],
        ]
        if pull.security_required:
            rows.append([Span("安全审查  "), Span("需人工审查 · 请核实审查记录", "yellow")])
        if roomy:
            rows.append([])
        rows.append(_pair([Span("GitHub ", "bold"), _ci_summary(pull.checks)],
                          [Span("查询 " + stamp, "muted")] if stamp else [], inner))
        if pull.checks:
            order = tuple(_CHECK_STATES)
            checks = sorted(pull.checks, key=lambda entry: order.index(entry[1]))
            index = min(index, len(checks) - 1)
            slots = height - 2 - len(rows) - 3
            for i in _window(len(checks), index, slots):
                name, state = checks[i]
                label, style = _CHECK_STATES[state]
                marker = "▸ " if i == index else "  "
                rows.append(_pair([Span(marker + truncate_text(name, inner - 12),
                                        "bold" if i == index else "plain")], [Span(label, style)], inner))
            footer += _tag("检查", tone, "↑↓ ")
            tail = _tag(f"{index + 1} / {len(pull.checks)}", tone)
    rows.append([])
    for line in wrap_display("本地下一步 " + record_text(next_action(item)), inner):
        rows.append([Span(line)])
    return _panel(width, height, tone, rows, title, extra, footer, tail)


def _detail_panel(workspace: dict, item: dict, times: dict[str, metrics.TicketTiming],
                  width: int, height: int, selected: str | None, focus: str,
                  by_time: bool, tab: str, document_index: int, rail: list[Line],
                  selected_stage: str | None, role_page: int, pull_view: PullView | None) -> list[Line]:
    if tab == "pull-request":
        return _pull_panel(workspace, pull_view, document_index, width, height)
    tone = "area_flow"
    inner = width - 4
    tickets = metrics.monitor_tickets(item, by_time, times)
    index = next((i for i, t in enumerate(tickets) if t["id"] == selected), 0)
    feature = item.get("selected_feature")
    rows = rail + [_tabs(tab, inner)]
    if tab == "overview":
        summary = _overview(item, tickets, inner)
        rows += summary[1:] if selected_stage == "verify" and focus == "roles" else summary
        if pull_view and not feature and not selected_stage:
            rows.append(_pull_summary(pull_view, inner))
    warnings = []
    if item.get("ownership_conflict"):
        warnings.append("部分归属不可用")
    if (item.get("implementation") or {}).get("problems"):
        warnings.append("执行记录不可用")
    if item.get("status") in ("invalid", "invalid-done"):
        warnings.append("规划记录异常")
    if warnings:
        rows.append(_field("! " + " · ".join(warnings), inner, "yellow"))
    extra, tail = [], []
    if tab == "documents":
        tail = _documents(item, rows, document_index, inner, height - 2)
    elif tab == "activity":
        tail = _history(item, rows, document_index, inner, height - 2)
    elif tab == "verification":
        rows += _verification(workspace, item, tickets, inner)
    elif tab == "overview" and selected_stage:
        body, tail = _roles(workflow.stage_roles(item, selected_stage), document_index, role_page,
                            inner, height - 2 - len(rows), focus == "roles", selected_stage == "verify", tickets)
        rows += body
    elif not tickets:
        rows.append([Span("暂无工单", "muted")])
        if tab == "overview":
            _documents(item, rows, 0, inner, height - 2, focused=False)
    else:
        extra = _tag("耗时↓" if by_time else "编号↑", tone, "s ")
        tail = _tag(f"{index + 1} / {len(tickets)}", tone)
        detail_height = 8 if inner >= 64 and height - len(rows) >= 15 else 3
        current = tickets[index]
        detail = _details(item, current, times.get(current["id"]), inner, detail_height)
        if tab == "tickets" and detail_height == 3:
            actor = "实施 " + record_text(current.get("implemented_by"))
            reviewer = "验证 " + record_text(current.get("verified_by"))
            detail.append(_field(actor, inner // 2, "green") + _field(reviewer, inner // 2, "check"))
        if (tab == "tickets" and current.get("implementation_note")
                and current.get("implementation") not in ("verified", "failed", "verifying")):
            detail.append(_field(record_text(current["implementation_note"]), inner, "yellow"))
        slots = height - len(rows) - len(detail) - 3
        rows.extend(_table(item, tickets, times, inner, slots, index, focus == "tickets"))
        rows.extend([[]] * (height - 2 - len(rows) - len(detail)))
        rows.extend(detail)

    scope = "工作区概览" if tab == "overview" else "工作区"
    if feature:
        scope = record_text(feature["id"]) + " " + record_text(feature.get("title"))
    if selected_stage == "verify" and tab == "overview":
        extra = _tag("审查明细", tone)
    title = _tag(truncate_text(scope, width - _size(extra) - 16), tone)
    slug = truncate_text(item.get("slug"), width - _size(title) - _size(extra) - 8)
    title += _tag(slug, tone)
    if focus == "roles":
        footer = _tag("角色", tone, "↑↓ ") + _tag("返回", tone, "Esc ")
        return _panel(width, height, tone, rows, title, extra, footer, tail)
    action = {"overview": "进入", "tickets": "文档", "documents": "返回"}.get(tab, "概览")
    footer = _tag("选择", tone, "↑↓ ") if tab != "verification" else _tag("验证角色", tone, "v ")
    if tab != "overview":
        footer += _tag("概览", tone, "Esc ")
    elif feature:
        footer = _tag("整体", tone, "Esc ")
    if metrics.feature_choices(item):
        footer += _tag("功能", tone, "f ")
    if tab in ("overview", "tickets", "documents"):
        footer += _tag(action, tone, "Enter ")
    if _size(footer) + _size(tail) + 16 <= width:
        footer += _tag("流程", tone, "PgDn ")
    return _panel(width, height, tone, rows, title, extra, footer, tail)


def enabled(data: dict | None, width: int, height: int, error: str | None) -> bool:
    if width < 80 or height < 24 or error or not isinstance(data, dict):
        return False
    items = data.get("workspaces")
    return isinstance(items, list) and any(isinstance(item, dict) for item in items)


def screen(data: dict, selected_slug: str | None, *, width: int, height: int, now: object,
           focus: str, selected_ticket: str | None, sort_by_time: bool, detail_tab: str,
           events: list[dict], document_index: int, scoped: dict,
           selected_stage: str | None, role_page: int = 0, pull_view: PullView | None = None) -> list[Line]:
    items = metrics.sidebar_workspaces(data, now)
    all_items = metrics.sidebar_workspaces({"workspaces": data.get("all_workspaces", items)}, now)
    active = next((i for i, w in enumerate(items) if w.get("slug") == selected_slug), 0)
    current = items[active]
    timings = metrics.ticket_timings(current)
    samples = []
    for item in all_items:
        recorded = timings if item is current else metrics.ticket_timings(item)
        samples.extend(recorded.values())
    top = min(11, 8 + (height - 24) // 3)
    bottom = height - top
    left = min(50, width - 52, width * 37 // 100)
    workspace_rows = min(bottom - 5, max(12, min(2 * len(items) + 2, bottom * 2 // 3)))
    sidebar = _workspaces(items, active, left, workspace_rows, focus == "workspace", now)
    activity = "工作区动态" if len(all_items) > 1 else "项目动态"
    rail = _rail(current, width - left - 4, selected_stage)
    if scoped.get("selected_feature"):
        timings = metrics.ticket_timings(scoped)
        activity = "功能动态"
    sidebar += _activity(events, left, bottom - workspace_rows, activity)
    table = _detail_panel(current, scoped, timings, width - left, bottom, selected_ticket,
                          focus, sort_by_time, detail_tab, document_index, rail, selected_stage, role_page, pull_view)
    return _top(data, all_items, samples, width, top, now) + [
        a + b for a, b in zip(sidebar, table, strict=True)
    ]
