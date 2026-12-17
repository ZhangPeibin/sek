"""Pure dependency graph layout for the TUI flow view."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GraphLayout:
    levels: list[list[dict]]
    edges: list[tuple[str, str]]
    missing: list[tuple[str, str]]
    cycle_nodes: list[str]
    level_of: dict[str, int] = field(default_factory=dict)


def _cycle_nodes(remaining: list[str], children: dict[str, list[str]]) -> list[str]:
    """Return only nodes that belong to a strongly connected component with a cycle."""
    index = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    cycle: set[str] = set()

    def strongconnect(node: str) -> None:
        nonlocal index
        indices[node] = index
        lowlink[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)
        for child in children.get(node, []):
            if child not in indices:
                strongconnect(child)
                lowlink[node] = min(lowlink[node], lowlink[child])
            elif child in on_stack:
                lowlink[node] = min(lowlink[node], indices[child])
        if lowlink[node] == indices[node]:
            component: list[str] = []
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.append(member)
                if member == node:
                    break
            if len(component) > 1 or (len(component) == 1 and node in children.get(node, [])):
                cycle.update(component)

    for node in remaining:
        if node not in indices:
            strongconnect(node)
    return sorted(cycle)


def build_graph(workspace: dict) -> GraphLayout:
    tickets = [
        item
        for item in (workspace.get("tickets") or [])
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
    ]
    nodes = {item["id"]: item for item in tickets}
    ids = sorted(nodes)
    blocked_by: dict[str, list[str]] = {ticket_id: [] for ticket_id in ids}
    edges: set[tuple[str, str]] = set()
    missing: set[tuple[str, str]] = set()

    for ticket_id in ids:
        seen: set[str] = set()
        for raw in nodes[ticket_id].get("blocked_by") or []:
            blocker = str(raw)
            if not blocker or blocker in seen:
                continue
            seen.add(blocker)
            if blocker not in nodes:
                missing.add((ticket_id, blocker))
                continue
            blocked_by[ticket_id].append(blocker)
            edges.add((blocker, ticket_id))

    sorted_edges = sorted(edges)
    children: dict[str, list[str]] = {ticket_id: [] for ticket_id in ids}
    indegree = {ticket_id: 0 for ticket_id in ids}
    for source, target in sorted_edges:
        children[source].append(target)
        indegree[target] += 1

    queue = sorted(ticket_id for ticket_id in ids if indegree[ticket_id] == 0)
    ordered: list[str] = []
    while queue:
        node = queue.pop(0)
        ordered.append(node)
        for child in sorted(children[node]):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
                queue.sort()

    ordered_set = set(ordered)
    remaining = sorted(ticket_id for ticket_id in ids if ticket_id not in ordered_set)
    cycle_nodes = _cycle_nodes(remaining, children)
    level_of: dict[str, int] = {}
    for ticket_id in ordered:
        levels = [
            level_of[blocker]
            for blocker in blocked_by.get(ticket_id, [])
            if blocker in level_of
        ]
        level_of[ticket_id] = max(levels) + 1 if levels else 0

    if remaining:
        base = max(level_of.values(), default=-1) + 1
        for ticket_id in cycle_nodes:
            level_of[ticket_id] = base
        pending = [ticket_id for ticket_id in remaining if ticket_id not in level_of]
        for _ in range(len(pending)):
            progressed = False
            for ticket_id in pending:
                if ticket_id in level_of:
                    continue
                parent_levels = [
                    level_of[blocker]
                    for blocker in blocked_by.get(ticket_id, [])
                    if blocker in level_of
                ]
                if parent_levels:
                    level_of[ticket_id] = max(parent_levels) + 1
                    progressed = True
            if not progressed:
                break
        for ticket_id in pending:
            if ticket_id not in level_of:
                level_of[ticket_id] = base + 1

    grouped: dict[int, list[dict]] = {}
    for ticket_id in ids:
        grouped.setdefault(level_of.get(ticket_id, 0), []).append(nodes[ticket_id])

    levels = [grouped[key] for key in sorted(grouped)]
    return GraphLayout(
        levels=levels,
        edges=sorted_edges,
        missing=sorted(missing),
        cycle_nodes=cycle_nodes,
        level_of=level_of,
    )
