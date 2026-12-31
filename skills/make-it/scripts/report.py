#!/usr/bin/env python3
"""Render and write the confirmation-ready implementation report."""

from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Iterable

REPORT_PATH = Path("reports") / "implementation-report.md"


def _list_lines(items: Iterable[object] | None, empty: str = "- None.") -> list[str]:
    values = [str(item) for item in (items or []) if str(item).strip()]
    if not values:
        return [empty]
    return [f"- {value}" for value in values]


def render_report(
    workspace_slug: str,
    state: dict[str, Any],
    *,
    commits: Iterable[object] | None = None,
    changed_files: Iterable[object] | None = None,
    verification: dict[str, Iterable[object]] | None = None,
    blockers: Iterable[object] | None = None,
    limitations: Iterable[object] | None = None,
    integration_actor: str | None = None,
    next_step: str | None = None,
) -> str:
    lines = [
        "# Implementation Report",
        "",
        f"**Workspace:** `.sek/planning/{workspace_slug}/`",
        "",
        "## Status",
        "",
        f"- Overall status: `{state.get('status', 'pending')}`",
    ]
    if state.get("status") == "failed":
        lines.append("- Confirmation: unavailable")
    elif state.get("awaiting_confirmation"):
        lines.append("- Confirmation: required before workflow completion")
    else:
        lines.append(
            "- Confirmation: "
            + ("confirmed" if state.get("status") == "completed" else "pending")
        )
    if integration_actor:
        lines.append(f"- Integration verifier: {integration_actor}")
    if next_step:
        lines.append(f"- Next step: {next_step}")
    lines.extend(["", "## Tickets", "", "| Ticket | Phase | Commit |", "|---|---|---|"])
    tickets = state.get("tickets") if isinstance(state.get("tickets"), dict) else {}
    for ticket_id in sorted(tickets):
        entry = tickets[ticket_id] if isinstance(tickets[ticket_id], dict) else {}
        lines.append(
            f"| {ticket_id} | {entry.get('status', 'pending')} | "
            f"{entry.get('commit', '') or '—'} |"
        )
    lines.extend(["", "## Commits", ""])
    lines.extend(_list_lines(commits))
    lines.extend(["", "## Changed Files", ""])
    lines.extend(_list_lines(changed_files))
    lines.extend(["", "## Verification", ""])
    verification = verification or {}
    lines.append("### Passed")
    lines.extend(_list_lines(verification.get("passed")))
    lines.append("")
    lines.append("### Failed")
    lines.extend(_list_lines(verification.get("failed")))
    lines.append("")
    lines.append("### Not Run")
    lines.extend(_list_lines(verification.get("not_run")))
    lines.extend(["", "## Blockers and Conflicts", ""])
    lines.extend(_list_lines(blockers))
    lines.extend(["", "## Known Limitations", ""])
    lines.extend(_list_lines(limitations))
    lines.extend(
        [
            "",
            "## Confirmation",
            "",
            "Confirm this report before the implementation workflow is considered complete."
            if state.get("awaiting_confirmation")
            else "Confirmation is unavailable.",
            "",
        ]
    )
    return "\n".join(lines)


def report_is_linked(path: Path) -> bool:
    return path.parent.is_symlink() or path.is_symlink()


def write_report(workspace: Path, text: str) -> Path:
    path = Path(workspace) / REPORT_PATH
    if report_is_linked(path):
        raise OSError("refusing to write implementation report through a symlink")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace the directory entry so a hard link cannot overwrite another file.
    output = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(output.name)
    try:
        with output:
            output.write(text.encode("utf-8"))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path
