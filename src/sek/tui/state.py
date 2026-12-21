"""Pure TUI state helpers and the session model."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from .. import config, status
from ..errors import SekError
from . import metrics, theme

LOGGER = logging.getLogger(__name__)

AREAS = ("workspaces", "board", "timeline", "flow")
AREA_KEYS = {
    "1": "workspaces",
    "2": "board",
    "3": "timeline",
    "4": "flow",
}
AREA_COMMANDS = {
    "overview": "top",
    "dashboard": "top",
    "tracking": "workspaces",
    "workspaces": "workspaces",
    "workspace": "workspaces",
    "board": "board",
    "kanban": "board",
    "timeline": "timeline",
    "flow": "flow",
    "graph": "flow",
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
    "g": "toggle-flow",
    "r": "refresh",
    "q": "quit",
    "ctrl-c": "quit",
    "tab": "next-area",
    "shift-tab": "prev-area",
    ":": "start-command",
    "/": "start-filter",
    "?": "help",
    "esc": "escape",
    "enter": "open",
    **{key: f"area-{name}" for key, name in AREA_KEYS.items()},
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
    return [
        item["slug"]
        for item in metrics.ordered_workspaces(data)
        if isinstance(item.get("slug"), str) and item["slug"]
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
    def __init__(
        self,
        project: Path,
        loader: Callable[[Path], dict] | None = None,
        *,
        theme_loader: Callable[[], str] | None = None,
        theme_saver: Callable[[str], None] | None = None,
    ) -> None:
        self.project = Path(project)
        self._loader = status.collect if loader is None else loader
        self._theme_loader = theme.startup_theme if theme_loader is None else theme_loader
        self._theme_saver = config.save_theme if theme_saver is None else theme_saver
        self.data = empty_data(self.project)
        self.selected_slug: str | None = None
        self.active_area = "workspaces"
        self.previous_area = "workspaces"
        self.pending_reveal: str | None = None
        self.scroll = 0
        self.error: str | None = None
        self.theme = self._theme_loader()
        self.theme_selector_index = 0
        self._theme_before_selector: str | None = None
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

    def reset_board(self) -> None:
        self.board_column = 0
        self.board_row = 0

    def move_selection(self, delta: int) -> None:
        slugs = workspace_slugs(self.visible_data())
        selected = move_slug(slugs, self.selected_slug, delta)
        if selected != self.selected_slug:
            self.selected_slug = selected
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
        if self.active_area == "board":
            self.move_board(0, delta)
        else:
            self.move_selection(delta)

    def move_horizontal(self, delta: int) -> None:
        if self.active_area == "board":
            self.move_board(delta, 0)

    def set_area(self, area: str) -> None:
        if area not in AREAS:
            return
        if area == "flow" and self.active_area != "flow":
            self.previous_area = self.active_area
        self.active_area = area
        self.pending_reveal = area
        if area == "board":
            self.clamp_board()

    def cycle_area(self, delta: int) -> None:
        index = AREAS.index(self.active_area) if self.active_area in AREAS else 0
        self.set_area(AREAS[(index + delta) % len(AREAS)])

    def toggle_flow(self) -> None:
        if self.active_area == "flow":
            target = self.previous_area
            if target not in AREAS or target == "flow":
                target = "workspaces"
            self.active_area = target
            self.pending_reveal = target
            return
        self.set_area("flow")

    def focus_top(self) -> None:
        self.scroll = 0
        self.pending_reveal = None

    def reveal_pending(
        self,
        offsets: dict[str, int],
        viewport_height: int,
        content_height: int,
    ) -> None:
        area = self.pending_reveal
        if area is None:
            return
        offset = max(0, int(offsets.get(area, 0)))
        viewport = max(0, int(viewport_height))
        if offset < self.scroll or offset >= self.scroll + viewport:
            max_scroll = max(0, int(content_height) - viewport)
            self.scroll = max(0, min(offset, max_scroll))
        self.pending_reveal = None

    def open_selection(self) -> None:
        if self.active_area in ("board", "timeline"):
            self.set_area("workspaces")

    def clear_filter(self) -> None:
        if not self.filter:
            return
        self.filter = ""
        previous = self.selected_slug
        self.selected_slug = choose_slug(workspace_slugs(self.visible_data()), previous)
        if self.selected_slug != previous:
            self.reset_board()

    def start_filter(self) -> None:
        self.mode = "filter"
        self.input_text = ""

    def start_command(self) -> None:
        self.mode = "command"
        self.input_text = ""

    def show_help(self) -> None:
        self.mode = "help"

    def open_theme_selector(self) -> None:
        names = theme.theme_names()
        if not names:
            return
        self._theme_before_selector = self.theme
        self.theme_selector_index = (
            names.index(self.theme) if self.theme in names else 0
        )
        self.theme = names[self.theme_selector_index]
        self.mode = "theme-select"
        self.input_text = ""
        self.notice = ""

    def move_theme_selection(self, delta: int) -> None:
        if self.mode != "theme-select":
            return
        names = theme.theme_names()
        if not names:
            return
        self.theme_selector_index = (
            self.theme_selector_index + delta
        ) % len(names)
        self.theme = names[self.theme_selector_index]

    def _persist_theme(self, name: str) -> bool:
        try:
            self._theme_saver(name)
        except (OSError, SekError) as exc:
            self.notice = f"could not save theme: {exc}"
            return False
        self.notice = ""
        return True

    def confirm_theme_selection(self) -> bool:
        if self.mode != "theme-select":
            return False
        chosen = self.theme
        self.mode = "normal"
        self._theme_before_selector = None
        self.input_text = ""
        self._persist_theme(chosen)
        return True

    def cancel_modal(self) -> None:
        if self.mode == "theme-select" and self._theme_before_selector is not None:
            self.theme = self._theme_before_selector
        self._theme_before_selector = None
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
        if len(parts) == 1 and command in AREA_COMMANDS:
            target = AREA_COMMANDS[command]
            if target == "top":
                self.focus_top()
            else:
                self.set_area(target)
            self.notice = ""
            return True
        if command == "refresh" and len(parts) == 1:
            self.refresh()
            self.notice = ""
            return True
        if command == "theme" and len(parts) == 1:
            self.open_theme_selector()
            return True
        if command == "themes" and len(parts) == 1:
            self.open_theme_selector()
            return True
        if command == "theme" and len(parts) == 2:
            chosen = theme.resolve(parts[1])
            if chosen is not None:
                self.theme = chosen.name
                self._persist_theme(chosen.name)
                return True
            self.notice = f"unknown theme: {parts[1]}"
            return False
        self.notice = f"unknown command: {text.strip()}"
        return False

    def active_scroll(self) -> int:
        return self.scroll

    def scroll_by(self, delta: int, page: int) -> None:
        self.scroll = max(0, self.scroll + delta * max(1, page))

    def clamp_scroll(self, viewport_height: int, content_height: int) -> None:
        self.scroll = clamp_scroll(self.scroll, content_height, viewport_height)
