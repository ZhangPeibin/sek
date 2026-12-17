"""Pure HTML rendering for the desktop planning status window.

This module imports no GUI toolkit, so the workspace-to-HTML rendering can be
tested without PySide6.
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any
from urllib.parse import quote


def _text(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _problems(*groups: Any) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for group in groups:
        for problem in group or []:
            text = str(problem)
            if text and text not in seen:
                seen.add(text)
                result.append(text)
    return result


def _stage_problems(stage: dict) -> list[str]:
    verification = stage.get("verification") or {}
    approval = stage.get("approval") or {}
    return _problems(
        stage.get("checks"),
        verification.get("problems"),
        approval.get("problems"),
    )


def workspace_label(workspace: dict) -> str:
    slug = str(workspace.get("slug") or "")
    status = str(workspace.get("status") or "")
    return f"{slug} · {status}"


def _issue_html(repo: str, issue: dict) -> str:
    number = issue.get("number")
    issue_id = issue.get("id")
    identity = str(issue_id) if issue_id else ""
    has_number = isinstance(number, int) and not isinstance(number, bool)
    if not has_number and not identity:
        return ""
    label = f"#{number}" if has_number else identity
    suffix = f" ({identity})" if has_number and identity else ""
    if repo and has_number:
        encoded_repo = quote(str(repo).strip("/"), safe="/")
        url = f"https://github.com/{encoded_repo}/issues/{number}"
        return f'<a href="{_text(url)}">{_text(label)}</a>{_text(suffix)}'
    return _text(label) + _text(suffix)


def render_workspace(workspace: dict) -> str:
    title = str(workspace.get("title") or workspace.get("slug") or "Workspace")
    slug = str(workspace.get("slug") or "")
    requirement = str(workspace.get("requirement") or "—")
    status = str(workspace.get("status") or "")
    current_stage = str(workspace.get("current_stage") or "")

    lines = [
        f"<h1>{_text(title)}</h1>",
        "<p>"
        f"<b>Workspace:</b> {_text(slug)}<br>"
        f"<b>Requirement:</b> {_text(requirement)}<br>"
        f"<b>Status:</b> {_text(status)}<br>"
        f"<b>Current stage:</b> {_text(current_stage)}"
        "</p>",
    ]

    attention = workspace.get("attention")
    if isinstance(attention, dict):
        lines.append("<h2>Attention</h2>")
        parts = [f"<b>Kind:</b> {_text(attention.get('kind') or '')}"]
        if attention.get("stage"):
            parts.append(f"<b>Stage:</b> {_text(attention['stage'])}")
        parts.append(f"<b>Message:</b> {_text(attention.get('message') or '')}")
        lines.append("<p>" + "<br>".join(parts) + "</p>")

    problems = [str(problem) for problem in workspace.get("problems") or [] if problem]
    if problems:
        lines.append("<h2>Problems</h2>")
        lines.append("<ul>" + "".join(f"<li>{_text(item)}</li>" for item in problems) + "</ul>")

    lines.append("<h2>Stages</h2>")
    stage_items: list[str] = []
    for stage in workspace.get("stages") or []:
        if not isinstance(stage, dict):
            continue
        stage_id = stage.get("id") or ""
        stage_status = stage.get("status") or ""
        parts = [f"<b>{_text(stage_id)}</b>: {_text(stage_status)}"]
        stage_problems = _stage_problems(stage)
        if stage_problems:
            parts.append(
                "<ul>" + "".join(f"<li>{_text(item)}</li>" for item in stage_problems) + "</ul>"
            )
        stage_items.append("<li>" + "".join(parts) + "</li>")
    if stage_items:
        lines.append("<ul>" + "".join(stage_items) + "</ul>")
    else:
        lines.append("<p>No stages reported.</p>")

    published = workspace.get("published")
    if isinstance(published, dict):
        repo = str(published.get("repo") or "")
        issues = published.get("issues") or []
        issue_items: list[str] = []
        for issue in issues:
            if not isinstance(issue, dict):
                continue
            rendered = _issue_html(repo, issue)
            if rendered:
                issue_items.append(f"<li>{rendered}</li>")
        publish_problems = published.get("problems") or []
        if issue_items or publish_problems:
            lines.append("<h2>Published issues</h2>")
            if issue_items:
                lines.append("<ul>" + "".join(issue_items) + "</ul>")
            if publish_problems:
                lines.append(
                    "<ul>"
                    + "".join(f"<li>{_text(item)}</li>" for item in publish_problems)
                    + "</ul>"
                )

    return "\n".join(lines)


def render_empty(project: Path | str) -> str:
    return (
        "<h1>Planning status</h1>"
        f"<p>No planning workspaces in {_text(project)}.</p>"
    )


def render_error(message: str, *, project: Path | str | None = None) -> str:
    lines = ["<h1>Status error</h1>", f"<pre>{_text(message)}</pre>"]
    if project is not None:
        lines.append(f"<p>Project: {_text(project)}</p>")
    return "\n".join(lines)
