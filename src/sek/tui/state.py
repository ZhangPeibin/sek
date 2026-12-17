"""Pure TUI state helpers and the session model."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from .. import status

LOGGER = logging.getLogger(__name__)

KEY_ACTIONS = {
    "j": "down",
    "k": "up",
    "down": "down",
    "up": "up",
    "pgup": "page-up",
    "pgdn": "page-down",
    "g": "toggle-view",
    "r": "refresh",
    "q": "quit",
    "ctrl-c": "quit",
}


def action_for_key(name: str) -> str | None:
    return KEY_ACTIONS.get(name)


def empty_data(project: Path | str | None = None) -> dict:
    return {
        "schema": 1,
        "project": str(project) if project is not None else "",
        "summary": {
            "workspaces": 0,
            "by_status": {
                "done": 0,
                "invalid-done": 0,
                "in-progress": 0,
                "invalid": 0,
            },
            "attention": 0,
            "features": 0,
            "tickets": 0,
            "published_issues": 0,
        },
        "workspaces": [],
    }


def workspace_slugs(data: dict) -> list[str]:
    workspaces = data.get("workspaces") if isinstance(data, dict) else None
    if not isinstance(workspaces, list):
        return []
    return [
        item["slug"]
        for item in workspaces
        if isinstance(item, dict) and isinstance(item.get("slug"), str) and item["slug"]
    ]


def choose_slug(slugs: list[str], previous: str | None) -> str | None:
    if previous in slugs:
        return previous
    return slugs[0] if slugs else None


def move_slug(slugs: list[str], current: str | None, delta: int) -> str | None:
    if not slugs:
        return None
    if current not in slugs:
        return slugs[0]
    index = slugs.index(current)
    return slugs[max(0, min(len(slugs) - 1, index + delta))]


def clamp_scroll(scroll: int, content_height: int, viewport_height: int) -> int:
    max_scroll = max(0, content_height - max(0, viewport_height))
    return max(0, min(int(scroll), max_scroll))


class Session:
    def __init__(self, project: Path, loader: Callable[[Path], dict] | None = None) -> None:
        self.project = Path(project)
        self._loader = status.collect if loader is None else loader
        self.data = empty_data(self.project)
        self.selected_slug: str | None = None
        self.view = "tracking"
        self.scroll = 0
        self.graph_scroll = 0
        self.error: str | None = None
        self.refresh()

    def refresh(self) -> bool:
        try:
            data = self._loader(self.project)
        except Exception as exc:  # boundary: keep the TUI usable and show the error
            LOGGER.exception("failed to load planning status for %s", self.project)
            self.error = str(exc) or exc.__class__.__name__
            return False
        if not isinstance(data, dict) or not isinstance(data.get("workspaces"), list):
            self.error = "invalid status data: expected a workspaces list"
            LOGGER.error("invalid status data for %s: %s", self.project, self.error)
            return False
        previous = self.selected_slug
        self.data = data
        self.error = None
        self.selected_slug = choose_slug(workspace_slugs(data), previous)
        if self.selected_slug != previous:
            self.scroll = 0
            self.graph_scroll = 0
        return True

    def selected_workspace(self) -> dict | None:
        if self.selected_slug is None:
            return None
        workspaces = self.data.get("workspaces", [])
        for item in workspaces:
            if isinstance(item, dict) and item.get("slug") == self.selected_slug:
                return item
        return None

    def move_selection(self, delta: int) -> None:
        slugs = workspace_slugs(self.data)
        selected = move_slug(slugs, self.selected_slug, delta)
        if selected != self.selected_slug:
            self.selected_slug = selected
            self.scroll = 0
            self.graph_scroll = 0

    def toggle_view(self) -> None:
        self.view = "graph" if self.view == "tracking" else "tracking"

    def active_scroll(self) -> int:
        return self.graph_scroll if self.view == "graph" else self.scroll

    def scroll_by(self, delta: int, page: int) -> None:
        value = max(0, self.active_scroll() + delta * max(1, page))
        if self.view == "graph":
            self.graph_scroll = value
        else:
            self.scroll = value

    def clamp_scroll(self, viewport_height: int, content_height: int) -> None:
        value = clamp_scroll(self.active_scroll(), content_height, viewport_height)
        if self.view == "graph":
            self.graph_scroll = value
        else:
            self.scroll = value
