"""Pure TUI state helpers and the session model."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .. import config, status
from ..errors import SekError
from . import controls, metrics, theme, workflow
from .pulls import PullView

LOGGER = logging.getLogger(__name__)

AREAS = ("portfolio", "run", "plan", "timeline", "agents")
DEFAULT_AREA = "dashboard"
AREA_KEYS = {
    "1": "portfolio",
    "2": "run",
    "3": "plan",
    "4": "timeline",
    "5": "agents",
}
AREA_COMMANDS = {
    "dashboard": "dashboard",
    "home": "dashboard",
    "portfolio": "portfolio",
    "overview": "portfolio",
    "run": "run",
    "plan": "plan",
    "workspaces": "plan",
    "workspace": "plan",
    "tracking": "plan",
    "timeline": "timeline",
    "agents": "agents",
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
    "s": "sort",
    "p": "pull-request",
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


def workspace_slugs(data: dict, now: object = None) -> list[str]:
    return [
        item["slug"]
        for item in metrics.sidebar_workspaces(data, now)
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
        self.feature_id: str | None = None
        self.selected_stage: str | None = None
        self.selected_ticket_id: str | None = None
        self.focus = "workspace"
        self.sort_by_time = True
        self.document_index = 0
        self.role_page = 0
        self.review_open = False
        self.pull_overrides: dict[str, int] = {}
        self.pull_view: PullView | None = None
        self.refresh_pull = False
        self.detail_tab = "overview"
        self.active_area = DEFAULT_AREA
        self.previous_area: str | None = None
        self.loaded_at: datetime | None = None
        self.now: datetime | None = None
        self._next_poll_at: datetime | None = None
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
        self.control = None
        self.agent_id = None
        self.agent_detail = False
        self.agent_ids = ()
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
        if self.active_area == "dashboard":
            result["all_workspaces"] = workspaces
        result["workspaces"] = visible
        return result

    def _moment(self, now: object = None) -> datetime:
        parsed = metrics.parse_time(now)
        return parsed if parsed is not None else datetime.now(timezone.utc)

    def is_active(self) -> bool:
        return metrics.has_active_execution(self.data)

    def refresh(self, now: object = None) -> bool:
        try:
            data = self._loader(self.project)
        except Exception as exc:  # boundary: keep the TUI usable and show the error
            # Loader messages and tracebacks can include untrusted subprocess output.
            LOGGER.error(
                "failed to load planning status (%s)", type(exc).__name__,
                exc_info=(SekError, SekError(1, "planning status unavailable"), None),
            )
            self.error = "status unavailable"
            if isinstance(exc, SekError) and "status script is not installed" in str(exc):
                self.error = "status script is not installed"
            return False
        if not isinstance(data, dict) or not isinstance(data.get("workspaces"), list):
            self.error = "invalid status data: expected a workspaces list"
            LOGGER.error("invalid status data for %s: %s", self.project, self.error)
            return False
        moment = self._moment(now)
        previous = self.selected_slug
        self.data = data
        self.now = moment
        self.loaded_at = moment
        self._next_poll_at = None
        self.error = None
        self.selected_slug = choose_slug(
            workspace_slugs(self.visible_data(), self.now), previous
        )
        if self.selected_slug != previous or (
            self.feature_id and self.feature_id not in metrics.feature_choices(self.selected_workspace() or {})
        ):
            self.reset_board()
            self.reset_ticket()
            self.scroll = 0
        self.clamp_board()
        self.clamp_ticket()
        return True

    def tick(self, now: object = None) -> bool:
        """Reload status on the 2-second cadence while execution is active."""
        moment = self._moment(now)
        self.now = moment
        if not self.is_active():
            self._next_poll_at = None
            return False
        if self._next_poll_at is None:
            self._next_poll_at = moment + metrics.POLL_INTERVAL
            return False
        if moment < self._next_poll_at:
            return False
        refreshed = self.refresh(now=moment)
        self._next_poll_at = moment + metrics.POLL_INTERVAL
        return refreshed

    def poll_delay(self, now: object = None) -> float | None:
        if not self.is_active():
            return None
        moment = self._moment(now)
        if self._next_poll_at is None:
            return metrics.POLL_INTERVAL.total_seconds()
        return max(0.0, (self._next_poll_at - moment).total_seconds())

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

    def workspace_tickets(self) -> list[dict]:
        workspace = self.selected_workspace()
        if not isinstance(workspace, dict):
            return []
        return metrics.monitor_tickets(metrics.scoped_workspace(workspace, self.feature_id), self.sort_by_time)

    def cycle_feature(self) -> None:
        choices = list(metrics.feature_choices(self.selected_workspace() or {}))
        if choices:
            index = choices.index(self.feature_id) + 1 if self.feature_id in choices else 0
            self.reset_ticket(choices[index % len(choices)])

    def toggle_sort(self) -> None:
        if self.active_area == "dashboard":
            self.sort_by_time = not self.sort_by_time
            self.scroll = 0

    def reset_ticket(self, feature_id: str | None = None) -> None:
        self.feature_id = feature_id
        self.selected_stage = None
        self.switch_tab("overview")
        tickets = self.workspace_tickets()
        self.selected_ticket_id = tickets[0]["id"] if tickets else None

    def clamp_ticket(self) -> None:
        tickets = self.workspace_tickets()
        ids = [str(ticket.get("id")) for ticket in tickets]
        if self.selected_ticket_id not in ids:
            self.selected_ticket_id = ids[0] if ids else None

    def move_ticket(self, delta: int) -> None:
        tickets = self.workspace_tickets()
        if not tickets:
            self.selected_ticket_id = None
            return
        ids = [str(ticket.get("id")) for ticket in tickets]
        if self.selected_ticket_id not in ids:
            self.selected_ticket_id = ids[0]
            return
        index = ids.index(self.selected_ticket_id)
        self.selected_ticket_id = ids[
            max(0, min(len(ids) - 1, index + delta))
        ]

    @property
    def show_docs(self) -> bool:
        return self.detail_tab == "documents"

    def switch_tab(self, tab: str) -> None:
        if self.review_open:
            self.review_open = False
            self.selected_stage = None
        self.detail_tab = tab
        self.focus = "workspace" if tab == "overview" else "tickets"
        self.document_index = 0
        self.role_page = 0
        self.scroll = 0

    def toggle_roles(self) -> None:
        closing = self.focus == "roles"
        if self.detail_tab == "verification":
            self.selected_stage = "verify"
        self.switch_tab("overview")
        if not closing:
            self.focus = "roles"
            self.selected_stage = self.selected_stage or workflow.delivery_stage(self.selected_workspace() or {})

    def toggle_review(self, *, ticket: bool = False) -> None:
        closing = self.review_open
        self.switch_tab("overview")
        if not closing:
            self.review_open = True
            self.focus = "roles"
            item = metrics.scoped_workspace(self.selected_workspace() or {}, self.feature_id)
            target = self.selected_ticket_id if ticket else None
            self.selected_stage, self.document_index = workflow.review_position(item, target)

    def cycle_tab(self, delta: int) -> None:
        tabs = tuple(metrics.DETAIL_TABS)
        index = tabs.index(self.detail_tab) if self.detail_tab in tabs else 0
        self.switch_tab(tabs[(index + delta) % len(tabs)])

    def toggle_focus(self) -> None:
        if self.active_area != "dashboard":
            return
        if self.focus == "workspace":
            self.switch_tab("tickets" if self.selected_ticket_id else "documents")
        else:
            self.switch_tab("overview")

    def move_selection(self, delta: int) -> None:
        slugs = workspace_slugs(self.visible_data(), self.now)
        selected = move_slug(slugs, self.selected_slug, delta)
        self._select_workspace(selected)

    def focus_blocker(self) -> None:
        if self.active_area != "dashboard":
            return
        blocker = metrics.dashboard_blocker(metrics.sidebar_workspaces(self.data, self.now))
        if blocker:
            if blocker not in self.visible_data()["workspaces"]:
                self.clear_filter()
            self.switch_tab("overview")
            self._select_workspace(blocker["slug"])

    def _select_workspace(self, selected: str | None) -> None:
        if selected != self.selected_slug:
            self.selected_slug = selected
            self.reset_board()
            self.reset_ticket()
            self.scroll = 0

    def _board_columns(self) -> list[tuple[str, str, list[dict]]]:
        workspace = self.selected_workspace()
        if not isinstance(workspace, dict):
            return []
        return metrics.run_lanes(workspace)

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

    def observe_agents(self, snapshot):
        self.agent_ids = tuple(row.id for row in snapshot.rows)
        if self.agent_id not in self.agent_ids:
            self.agent_id = next(iter(self.agent_ids), None)
            self.agent_detail = False
            if self.active_area == "agents":
                self.scroll = 0

    def follow_agent(self, links):
        if self.active_area == "agents":
            matches = [link for link in links if link["session"] == self.agent_id]
            if len(matches) == 1 and matches[0]["workspace"] in workspace_slugs(self.visible_data(), self.now):
                self.selected_slug = matches[0]["workspace"]
                self.reset_board()
                self.reset_ticket()
                self.set_area("flow")
                return
        elif self.active_area in ("flow", "dashboard"):
            matches = [link for link in links if link["workspace"] == self.selected_slug]
            if matches:
                ids = [link["session"] for link in matches]
                self.agent_id = ids[0] if self.agent_id not in ids else ids[(ids.index(self.agent_id)+1) % len(ids)]
                self.agent_detail = True
                self.set_area("agents")
                return
        self.notice = "No verified session link"

    def move_vertical(self, delta: int) -> None:
        if self.active_area == "agents":
            if self.agent_id in self.agent_ids:
                current = self.agent_ids.index(self.agent_id)
                self.agent_id = self.agent_ids[max(0, min(len(self.agent_ids)-1, current+delta))]
                self.scroll = 0
        elif self.active_area == "run":
            self.move_board(0, delta)
        elif self.active_area == "dashboard" and self.detail_tab in ("documents", "activity"):
            item = metrics.scoped_workspace(self.selected_workspace() or {}, self.feature_id)
            rows = metrics.workspace_documents(item) if self.show_docs else metrics.activity_events(item)
            self.document_index = max(0, min(self.document_index + delta, len(rows) - 1))
        elif self.active_area == "dashboard" and self.detail_tab == "verification":
            return
        elif self.active_area == "dashboard" and self.detail_tab == "pull-request":
            pull = self.pull_view.pull if self.pull_view else None
            count = len(pull.checks) if pull else 0
            self.document_index = max(0, min(self.document_index + delta, count - 1))
        elif self.active_area == "dashboard" and self.focus == "roles":
            item = metrics.scoped_workspace(self.selected_workspace() or {}, self.feature_id)
            roles = workflow.stage_roles(item, self.selected_stage or workflow.delivery_stage(item))
            self.document_index = max(0, min(self.document_index + delta, len(roles) - 1))
            self.role_page = 0
        elif self.active_area == "dashboard" and self.focus == "tickets":
            self.move_ticket(delta)
        else:
            self.move_selection(delta)

    def move_horizontal(self, delta: int) -> None:
        if self.active_area == "run":
            self.move_board(delta, 0)
        elif self.active_area == "dashboard" and not self.scroll:
            workspace = self.selected_workspace()
            if workspace:
                stages = workflow.STAGES
                current = self.selected_stage or workflow.delivery_stage(workspace)
                self.selected_stage = stages[(stages.index(current) + delta) % len(stages)]
                if self.focus == "roles":
                    self.document_index = self.role_page = 0

    def set_area(self, area: str) -> None:
        if area not in AREAS and area not in ("dashboard", "flow"):
            return
        if area == "flow" and self.active_area != "flow":
            self.previous_area = self.active_area
        self.scroll = 0
        self.active_area = area
        self.detail_tab = "overview"
        if area != "dashboard":
            if self.review_open:
                self.switch_tab("overview")
            if self.feature_id:
                self.reset_ticket()
            self.focus = "workspace"
        if area == "run":
            self.clamp_board()
        if area == "dashboard":
            self.clamp_ticket()

    def cycle_area(self, delta: int) -> None:
        if self.active_area in AREAS:
            index = AREAS.index(self.active_area)
        else:
            index = -1 if delta > 0 else 0
        self.set_area(AREAS[(index + delta) % len(AREAS)])

    def toggle_flow(self) -> None:
        if self.active_area == "flow":
            target = self.previous_area
            if target not in AREAS and target != "dashboard":
                target = "plan"
            self.scroll = 0
            self.active_area = target
            return
        self.set_area("flow")

    def focus_top(self) -> None:
        self.scroll = 0

    def open_selection(self) -> None:
        if self.active_area == "dashboard" and self.selected_slug:
            self.scroll = 0
            if self.focus == "roles":
                self.role_page += 1
            elif self.detail_tab == "tickets":
                self.switch_tab("documents")
            elif self.show_docs and self.selected_ticket_id:
                self.switch_tab("tickets")
            else:
                self.toggle_focus()
            return
        if self.active_area == "agents" and self.agent_id:
            self.agent_detail = not self.agent_detail
            self.scroll = 0
        if self.active_area in ("run", "timeline"):
            self.set_area("plan")

    def clear_filter(self) -> None:
        if not self.filter:
            return
        self.filter = ""
        previous = self.selected_slug
        self.selected_slug = choose_slug(
            workspace_slugs(self.visible_data(), self.now), previous
        )
        if self.selected_slug != previous:
            self.reset_board()
            self.reset_ticket()
            self.scroll = 0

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
        self.control = None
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
            self.selected_slug = choose_slug(
                workspace_slugs(self.visible_data(), self.now), previous
            )
            if self.selected_slug != previous:
                self.reset_board()
                self.reset_ticket()
                self.scroll = 0
        elif mode == "command":
            self.run_command(text)

    def run_command(self, text: str) -> bool:
        parts = text.strip().split()
        if not parts:
            return False
        command = parts[0].lower()
        selected = self.agent_id if self.active_area == "agents" else None
        request = controls.prepare(parts, selected)
        if request:
            self.control = request
            self.mode = "confirm-control"
            return True
        if command in ("q", "quit"):
            self.quit_requested = True
            return True
        if len(parts) == 1 and command in AREA_COMMANDS:
            self.set_area(AREA_COMMANDS[command])
            self.notice = ""
            return True
        if command == "refresh" and len(parts) == 1:
            self.refresh_pull = True
            refreshed = self.refresh()
            if refreshed:
                self.notice = ""
            return refreshed
        if command == "pr" and self.active_area == "dashboard" and self.selected_slug:
            if len(parts) == 2 and parts[1] == "auto":
                self.pull_overrides.pop(self.selected_slug, None)
            elif len(parts) == 2 and re.fullmatch(r"[1-9][0-9]{0,8}", parts[1]):
                self.pull_overrides[self.selected_slug] = int(parts[1])
            else:
                self.notice = "用法  :pr 编号  /  :pr auto"
                return False
            self.switch_tab("pull-request")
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
