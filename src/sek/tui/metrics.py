"""Pure progress and grouping helpers for the planning tracker TUI."""

from __future__ import annotations

STAGE_DONE = {"approved", "verified"}
TICKET_COLUMNS = (
    ("pending", "Pending"),
    ("in-progress", "In Progress"),
    ("done", "Done"),
)


def _tickets(workspace: dict) -> list[dict]:
    entries = workspace.get("tickets") if isinstance(workspace, dict) else None
    if not isinstance(entries, list):
        return []
    return [
        item
        for item in entries
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
    ]


def _stages(workspace: dict) -> list[dict]:
    entries = workspace.get("stages") if isinstance(workspace, dict) else None
    if not isinstance(entries, list):
        return []
    return [
        item
        for item in entries
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]


def stage_counts(workspace: dict) -> tuple[int, int]:
    stages = _stages(workspace)
    completed = sum(
        1
        for stage in stages
        if str(stage.get("status") or "") in STAGE_DONE
    )
    return completed, len(stages)


def workspace_percent(workspace: dict) -> int:
    completed, total = stage_counts(workspace)
    if total:
        return round(completed * 100 / total)
    return 100 if str(workspace.get("status") or "") == "done" else 0


def overall_percent(data: dict) -> int:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return 0
    entries = [item for item in workspaces if isinstance(item, dict)]
    if not entries:
        return 0
    total = sum(workspace_percent(item) for item in entries)
    return round(total / len(entries))


def ordered_workspaces(data: dict) -> list[dict]:
    raw = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    entries = [item for item in raw if isinstance(item, dict)]
    return sorted(
        entries,
        key=lambda item: str(item.get("updated_at") or ""),
        reverse=True,
    )


def ticket_counts(workspace: dict) -> dict[str, int]:
    counts = {"total": 0, "pending": 0, "in-progress": 0, "done": 0}
    for ticket in _tickets(workspace):
        counts["total"] += 1
        status = str(ticket.get("status") or "")
        if status in counts and status != "total":
            counts[status] += 1
    return counts


def acceptance_percent(ticket: dict) -> int | None:
    acceptance = ticket.get("acceptance") if isinstance(ticket, dict) else None
    if not isinstance(acceptance, dict):
        return None
    checked = acceptance.get("checked")
    total = acceptance.get("total")
    if (
        not isinstance(checked, int)
        or isinstance(checked, bool)
        or not isinstance(total, int)
        or isinstance(total, bool)
        or total <= 0
    ):
        return None
    clamped = max(0, min(checked, total))
    return round(clamped * 100 / total)


def ticket_columns(workspace: dict) -> list[tuple[str, str, list[dict]]]:
    tickets = _tickets(workspace)
    known = {status for status, _ in TICKET_COLUMNS}
    columns: list[tuple[str, str, list[dict]]] = [
        (status, label, []) for status, label in TICKET_COLUMNS
    ]
    extras: dict[str, list[dict]] = {}
    for ticket in tickets:
        status = str(ticket.get("status") or "pending")
        if status in known:
            for index, (column_status, _, items) in enumerate(columns):
                if column_status == status:
                    items.append(ticket)
                    break
        else:
            extras.setdefault(status, []).append(ticket)
    for status in sorted(extras):
        label = status.replace("-", " ").title()
        columns.append((status, label, extras[status]))
    return columns


def features_with_progress(workspace: dict) -> list[dict]:
    features = workspace.get("features") if isinstance(workspace, dict) else None
    if not isinstance(features, list):
        return []
    tickets = {ticket["id"]: ticket for ticket in _tickets(workspace)}
    result: list[dict] = []
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(feature.get("id"), str):
            continue
        ticket_ids = [
            item for item in feature.get("tickets") or [] if isinstance(item, str)
        ]
        known = [tickets[item] for item in ticket_ids if item in tickets]
        done = sum(1 for ticket in known if str(ticket.get("status")) == "done")
        result.append(
            {
                "id": feature["id"],
                "title": str(feature.get("title") or ""),
                "spec_ready": bool(feature.get("spec_ready")),
                "done": done,
                "total": len(known),
            }
        )
    return result
