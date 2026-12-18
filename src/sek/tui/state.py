"""Pure TUI state helpers and the session model."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable

from .. import status
from . import metrics, theme

LOGGER = logging.getLogger(__name__)

ENV_REFRESH_INTERVAL = "SEK_TUI_REFRESH_INTERVAL"
DEFAULT_REFRESH_INTERVAL = 5.0


def parse_refresh_interval(environ: dict[str, str] | None = None) -> float:
    env = os.environ if environ is None else environ
    raw = env.get(ENV_REFRESH_INTERVAL)
    if raw is None or not str(raw).strip():
        return DEFAULT_REFRESH_INTERVAL
    try:
        value = float(str(raw).strip())
    except ValueError:
        return DEFAULT_REFRESH_INTERVAL
    if value != value or value <= 0:
        return 0.0
    return min(value, 3600.0)

VIEWS = ("overview", "tracking", "board", "timeline", "graph")
VIEW_KEYS = {
    "1": "overview",
    "2": "tracking",
    "3": "board",
    "4": "timeline",
    "5": "graph",
}
VIEW_COMMANDS = {
    "overview": "overview",
    "dashboard": "overview",
    "tracking": "tracking",
    "workspaces": "tracking",
    "workspace": "tracking",
    "board": "board",
    "kanban": "board",
    "timeline": "timeline",
    "flow": "graph",
    "graph": "graph",
}

KEY_ACTIONS = {
    "j": "down",
    "k": "up",
    "down": "down",
    "up": "up",
    "h": "left",
    "l": "right",
    "left": "left",
    "right": "right",
    "pgup": "page-up",
    "pgdn": "page-down",
    "g": "toggle-view",
    "r": "refresh",
    "a": "toggle-auto",
    "q": "quit",
    "ctrl-c": "quit",
    "tab": "next-view",
    "shift-tab": "prev-view",
    ":": "start-command",
    "/": "start-filter",
    "?": "help",
    "esc": "escape",
    "enter": "open",
    **{key: f"view-{name}" for key, name in VIEW_KEYS.items()},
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
        self.view = "overview"
        self.scroll = 0
        self.graph_scroll = 0
        self.view_scrolls = {name: 0 for name in ("overview", "board", "timeline")}
        self.error: str | None = None
        self.theme = theme.default_theme()
        interval = parse_refresh_interval()
        self.refresh_interval: float = (
            interval if interval > 0 else DEFAULT_REFRESH_INTERVAL
        )
        self.auto_refresh = interval > 0
        self.filter = ""
        self.mode = "normal"
        self.input_text = ""
        self.notice = ""
        self.board_column = 0
        self.board_row = 0
        self.quit_requested = False
        self.refresh()

    def visible_data(self) -> dict:
        data = self.data
        if not self.filter or not isinstance(data, dict):
            return data
        workspaces = data.get("workspaces") if isinstance(data.get("workspaces"), list) else []
        needle = self.filter.lower()

        def matches(item: dict) -> bool:
            haystack = " ".join(
                str(item.get(key) or "") for key in ("slug", "title", "requirement")
            ).lower()
            return needle in haystack

        visible = [item for item in workspaces if isinstance(item, dict) and matches(item)]
        result = dict(data)
        result["workspaces"] = visible
        return result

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
        self.selected_slug = choose_slug(workspace_slugs(self.visible_data()), previous)
        if self.selected_slug != previous:
            self.reset_scrolls()
            self.reset_board()
        return True

    def selected_workspace(self) -> dict | None:
        if self.selected_slug is None:
            return None
        workspaces = self.visible_data().get("workspaces", [])
        for item in workspaces:
            if isinstance(item, dict) and item.get("slug") == self.selected_slug:
                return item
        return None

    def reset_scrolls(self) -> None:
        self.scroll = 0
        self.graph_scroll = 0
        for name in self.view_scrolls:
            self.view_scrolls[name] = 0

    def reset_board(self) -> None:
        self.board_column = 0
        self.board_row = 0

    def move_selection(self, delta: int) -> None:
        slugs = workspace_slugs(self.visible_data())
        selected = move_slug(slugs, self.selected_slug, delta)
        if selected != self.selected_slug:
            self.selected_slug = selected
            self.reset_scrolls()
            self.reset_board()

    def _board_columns(self) -> list[tuple[str, str, list[dict]]]:
        workspace = self.selected_workspace()
        if not isinstance(workspace, dict):
            return []
        return metrics.ticket_columns(workspace)

    def board_selection(self) -> tuple[int, int]:
        return (self.board_column, self.board_row)

    def clamp_board(self) -> None:
        columns = self._board_columns()
        if not columns:
            self.reset_board()
            return
        self.board_column = max(0, min(self.board_column, len(columns) - 1))
        rows = columns[self.board_column][2]
        if not rows:
            self.board_row = 0
        else:
            self.board_row = max(0, min(self.board_row, len(rows) - 1))

    def move_board(self, delta_column: int, delta_row: int) -> None:
        columns = self._board_columns()
        if not columns:
            self.reset_board()
            return
        self.clamp_board()
        if delta_column:
            self.board_column = max(
                0, min(len(columns) - 1, self.board_column + delta_column)
            )
            self.board_row = 0
        if delta_row:
            rows = columns[self.board_column][2]
            if rows:
                self.board_row = max(
                    0, min(len(rows) - 1, self.board_row + delta_row)
                )

    def move_vertical(self, delta: int) -> None:
        if self.view == "board":
            self.move_board(0, delta)
        else:
            self.move_selection(delta)

    def move_horizontal(self, delta: int) -> None:
        if self.view == "board":
            self.move_board(delta, 0)

    def set_view(self, view: str) -> None:
        if view in VIEWS:
            self.view = view
            if view == "board":
                self.clamp_board()

    def cycle_view(self, delta: int) -> None:
        index = VIEWS.index(self.view) if self.view in VIEWS else 0
        self.set_view(VIEWS[(index + delta) % len(VIEWS)])

    def toggle_view(self) -> None:
        self.view = "graph" if self.view != "graph" else "tracking"

    def open_selection(self) -> None:
        if self.view in ("overview", "board", "timeline"):
            self.set_view("tracking")

    def toggle_auto_refresh(self) -> None:
        self.auto_refresh = not self.auto_refresh

    def clear_filter(self) -> None:
        if not self.filter:
            return
        self.filter = ""
        previous = self.selected_slug
        self.selected_slug = choose_slug(workspace_slugs(self.visible_data()), previous)
        if self.selected_slug != previous:
            self.reset_scrolls()
            self.reset_board()

    def start_filter(self) -> None:
        self.mode = "filter"
        self.input_text = ""

    def start_command(self) -> None:
        self.mode = "command"
        self.input_text = ""

    def show_help(self) -> None:
        self.mode = "help"

    def cancel_modal(self) -> None:
        self.mode = "normal"
        self.input_text = ""

    def input_char(self, char: str) -> None:
        if self.mode in ("filter", "command"):
            self.input_text += char

    def backspace(self) -> None:
        if self.mode in ("filter", "command"):
            self.input_text = self.input_text[:-1]

    def submit_input(self) -> None:
        mode = self.mode
        text = self.input_text.strip()
        self.mode = "normal"
        self.input_text = ""
        if mode == "filter":
            self.filter = text
            previous = self.selected_slug
            self.selected_slug = choose_slug(workspace_slugs(self.visible_data()), previous)
            if self.selected_slug != previous:
                self.reset_scrolls()
                self.reset_board()
        elif mode == "command":
            self.run_command(text)

    def run_command(self, text: str) -> bool:
        parts = text.strip().split()
        if not parts:
            return False
        command = parts[0].lower()
        if command in ("q", "quit"):
            self.quit_requested = True
            return True
        if len(parts) == 1 and command in VIEW_COMMANDS:
            self.set_view(VIEW_COMMANDS[command])
            self.notice = ""
            return True
        if command == "refresh" and len(parts) == 1:
            self.refresh()
            self.notice = ""
            return True
        if command == "auto" and len(parts) <= 2:
            if len(parts) == 1:
                self.toggle_auto_refresh()
                self.notice = ""
                return True
            setting = parts[1].lower()
            if setting in ("on", "off"):
                self.auto_refresh = setting == "on"
                self.notice = ""
                return True
            self.notice = "usage: auto [on|off]"
            return False
        if command == "theme" and len(parts) == 2:
            chosen = theme.resolve(parts[1])
            if chosen is not None:
                self.theme = chosen.name
                self.notice = ""
                return True
            self.notice = f"unknown theme: {parts[1]}"
            return False
        self.notice = f"unknown command: {text.strip()}"
        return False

    def _set_active_scroll(self, value: int) -> None:
        if self.view == "graph":
            self.graph_scroll = value
        elif self.view == "tracking":
            self.scroll = value
        else:
            self.view_scrolls[self.view] = value

    def active_scroll(self) -> int:
        if self.view == "graph":
            return self.graph_scroll
        if self.view == "tracking":
            return self.scroll
        return self.view_scrolls.get(self.view, 0)

    def scroll_by(self, delta: int, page: int) -> None:
        value = max(0, self.active_scroll() + delta * max(1, page))
        self._set_active_scroll(value)

    def clamp_scroll(self, viewport_height: int, content_height: int) -> None:
        value = clamp_scroll(self.active_scroll(), content_height, viewport_height)
        self._set_active_scroll(value)
