"""Curses application loop for the planning tracker TUI."""

from __future__ import annotations

import curses
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

from ..runtime.managed import associations
from ..runtime.observation import SessionIndex, Snapshot
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import controls, monitor, render, theme
from .pulls import PullMonitor
from .state import Session

LOGGER = logging.getLogger(__name__)


def _init_attrs(theme_name: str | None = None) -> dict[str, int]:
    attrs: dict[str, int] = {
        "plain": 0,
        "monitor_focus": curses.A_REVERSE | curses.A_BOLD,
        "focus_dev": curses.A_REVERSE | curses.A_BOLD,
        "focus_check": curses.A_REVERSE | curses.A_BOLD,
        "bold": curses.A_BOLD,
        "title": curses.A_BOLD,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "selected_strong": curses.A_REVERSE | curses.A_BOLD,
        "muted": curses.A_DIM,
        "border": curses.A_DIM,
        "divider": curses.A_DIM,
        "accent": curses.A_BOLD,
        "error": curses.A_BOLD,
        "tab": curses.A_DIM,
        "tab_active": curses.A_BOLD | curses.A_UNDERLINE,
        "area_workspaces": curses.A_BOLD,
        "area_board": curses.A_BOLD,
        "area_timeline": curses.A_BOLD,
        "area_flow": curses.A_BOLD,
        "green": 0,
        "blue": 0,
        "yellow": 0,
        "red": 0,
        "gray": curses.A_DIM,
        "grad1": 0,
        "grad2": 0,
        "grad3": 0,
        "grad4": 0,
        "grad5": 0,
        "pill_green": curses.A_BOLD,
        "pill_yellow": curses.A_BOLD,
        "pill_red": curses.A_BOLD,
        "pill_blue": curses.A_BOLD,
        "pill_gray": curses.A_BOLD,
    }
    if os.environ.get("NO_COLOR") or not curses.has_colors():
        return attrs
    chosen = theme.resolve(theme_name) or theme.resolve(theme.DEFAULT_THEME)
    if chosen is None:
        return attrs
    try:
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            # Default background is optional and unsupported on some terminals.
            pass
        color_constants = {
            "green": curses.COLOR_GREEN,
            "yellow": curses.COLOR_YELLOW,
            "red": curses.COLOR_RED,
            "blue": curses.COLOR_CYAN,
            "accent": curses.COLOR_MAGENTA,
            "muted": curses.COLOR_WHITE,
            "border": curses.COLOR_WHITE,
            "divider": curses.COLOR_WHITE,
            "gray": curses.COLOR_WHITE,
            "tab": curses.COLOR_WHITE,
            "tab_active": curses.COLOR_CYAN,
            "area_workspaces": curses.COLOR_BLUE,
            "area_board": curses.COLOR_YELLOW,
            "area_timeline": curses.COLOR_GREEN,
            "area_flow": curses.COLOR_MAGENTA,
            "grad1": curses.COLOR_MAGENTA,
            "grad2": curses.COLOR_MAGENTA,
            "grad3": curses.COLOR_CYAN,
            "grad4": curses.COLOR_GREEN,
            "grad5": curses.COLOR_GREEN,
            "pill_green": curses.COLOR_GREEN,
            "pill_yellow": curses.COLOR_YELLOW,
            "pill_red": curses.COLOR_RED,
            "pill_blue": curses.COLOR_CYAN,
            "pill_gray": curses.COLOR_WHITE,
        }
        supports_256 = getattr(curses, "COLORS", 0) >= 256
        background_color = -1
        foreground_color = -1
        if chosen.background:
            if supports_256:
                background_color = theme.color_index(chosen.background)
            else:
                background_color = curses.COLOR_WHITE
        if chosen.foreground:
            if supports_256:
                foreground_color = theme.color_index(chosen.foreground)
            else:
                foreground_color = curses.COLOR_BLUE
        pill_foreground = (
            background_color if background_color != -1 else curses.COLOR_BLACK
        )
        for index, token in enumerate(theme.TOKENS, start=1):
            if supports_256:
                color = theme.color_index(chosen.palette[token])
            else:
                color = color_constants.get(token, curses.COLOR_WHITE)
            try:
                if token in theme.PILL_TOKENS:
                    curses.init_pair(index, pill_foreground, color)
                else:
                    curses.init_pair(index, color, background_color)
            except curses.error:
                continue
            pair = curses.color_pair(index)
            if token == "accent":
                attrs[token] = pair | curses.A_BOLD
            elif token == "tab_active":
                attrs[token] = pair | curses.A_BOLD | curses.A_UNDERLINE
            elif token in ("muted", "border", "divider", "gray", "tab"):
                attrs[token] = pair | curses.A_DIM
            elif (
                token in theme.PILL_TOKENS
                or token.startswith("grad")
                or token.startswith("area_")
            ):
                attrs[token] = pair | curses.A_BOLD
            else:
                attrs[token] = pair
        if supports_256:
            selection_background = theme.color_index(chosen.selection)
            selection_foreground = theme.color_index(chosen.palette["accent"])
            strong_foreground = (
                foreground_color if foreground_color != -1 else curses.COLOR_WHITE
            )
        else:
            selection_background = curses.COLOR_BLUE
            selection_foreground = curses.COLOR_CYAN
            strong_foreground = curses.COLOR_WHITE
        selection_index = len(theme.TOKENS) + 2
        try:
            curses.init_pair(
                selection_index, selection_foreground, selection_background
            )
            attrs["selected"] = (
                curses.color_pair(selection_index) | curses.A_BOLD
            )
            curses.init_pair(
                selection_index + 1, strong_foreground, selection_background
            )
            attrs["selected_strong"] = (
                curses.color_pair(selection_index + 1) | curses.A_BOLD
            )
        except curses.error:
            # Selection background is best effort; reverse video still works.
            pass
        index = selection_index + 1
        for token, (fallback, shade) in theme.MONITOR_SHADES.items():
            attrs[token] = attrs[fallback]
            if supports_256 and chosen.name == "sek_dark":
                index += 1
                try:
                    curses.init_pair(index, theme.color_index(shade), background_color)
                    attrs[token] = curses.color_pair(index)
                except curses.error:
                    continue
        if supports_256:
            focus_bg = theme.color_index(chosen.palette["area_workspaces"])
            for token, shade in theme.MONITOR_SELECTION.items():
                index += 1
                fg = theme.color_index(shade) if chosen.name == "sek_dark" else pill_foreground
                try:
                    curses.init_pair(index, fg, focus_bg)
                    attrs[token] = curses.color_pair(index) | curses.A_BOLD
                except curses.error:
                    continue
        if background_color != -1:
            base_index = len(theme.TOKENS) + 1
            try:
                curses.init_pair(base_index, foreground_color, background_color)
                base_pair = curses.color_pair(base_index)
                attrs["plain"] = base_pair
                attrs["bold"] = base_pair | curses.A_BOLD
            except curses.error:
                pass
        attrs["title"] = attrs["accent"] | curses.A_BOLD
        attrs["error"] = attrs["red"] | curses.A_BOLD
    except curses.error:
        # Color setup is best effort; plain attributes still render the screen.
        pass
    return attrs


def _map_key(key: int) -> str | None:
    if key in (ord("q"), ord("Q"), 3):
        return "quit"
    if key in (ord("["), ord("]")):
        return "prev-tab" if key == ord("[") else "next-tab"
    if key == ord("f"):
        return "feature"
    if key == ord("v"):
        return "roles"
    if key == ord("e"):
        return "evidence"
    if key == ord("c"):
        return "review"
    if key == ord("p"):
        return "pull-request"
    if key == ord("b"):
        return "follow-agent"
    if key in (ord("g"), ord("G")):
        return "toggle-flow"
    if key in (ord("s"), ord("S")):
        return "sort"
    if key in (ord("r"), ord("R")):
        return "refresh"
    if key in (curses.KEY_UP, ord("k"), ord("K")):
        return "up"
    if key in (curses.KEY_DOWN, ord("j"), ord("J")):
        return "down"
    if key in (curses.KEY_LEFT, ord("h"), ord("H")):
        return "left"
    if key in (curses.KEY_RIGHT, ord("l"), ord("L")):
        return "right"
    if key == curses.KEY_HOME:
        return "home"
    if key == curses.KEY_PPAGE:
        return "page-up"
    if key == curses.KEY_NPAGE:
        return "page-down"
    if key == 9:
        return "next-area"
    if key in (curses.KEY_BTAB, 353):
        return "prev-area"
    if key == ord(":"):
        return "start-command"
    if key == ord("/"):
        return "start-filter"
    if key == ord("?"):
        return "help"
    if key == 27:
        return "escape"
    if key in (10, 13, curses.KEY_ENTER):
        return "open"
    areas = {
        ord("1"): "portfolio",
        ord("2"): "run",
        ord("3"): "plan",
        ord("4"): "timeline",
        ord("5"): "agents",
    }
    if key in areas:
        return f"area-{areas[key]}"
    return None


def _draw_lines(
    screen,
    lines: list[list[render.Span]],
    attrs: dict[str, int],
    *,
    width: int,
    start_row: int = 0,
    start_col: int = 0,
) -> None:
    for row_offset, line in enumerate(lines):
        row = start_row + row_offset
        column = start_col
        for span in line:
            if column >= start_col + width:
                break
            if not span.text:
                continue
            attr = attrs.get(span.style, 0)
            try:
                screen.addstr(row, column, span.text, attr)
            except curses.error:
                # Writing the lower-right cell can fail after the text is drawn.
                pass
            column += render.display_width(span.text)


def _draw(
    screen,
    lines: list[list[render.Span]],
    width: int,
    height: int,
    attrs: dict[str, int],
) -> None:
    screen.erase()
    _draw_lines(screen, lines[:height], attrs, width=width)
    screen.refresh()


def _handle_modal_key(session: Session, key: int) -> None:
    if session.mode == "confirm-control":
        if key in (27, 3, ord("n"), ord("N")):
            session.cancel_modal()
        return
    if session.mode == "help":
        if key in (27, ord("?"), ord("q"), ord("Q"), 3):
            session.cancel_modal()
        return
    if session.mode == "theme-select":
        if key == curses.KEY_UP:
            session.move_theme_selection(-1)
        elif key == curses.KEY_DOWN:
            session.move_theme_selection(1)
        elif key in (10, 13, curses.KEY_ENTER):
            session.confirm_theme_selection()
        elif key == 27:
            session.cancel_modal()
        return
    if key in (27, 3):
        session.cancel_modal()
    elif key in (10, 13, curses.KEY_ENTER):
        session.submit_input()
    elif key in (curses.KEY_BACKSPACE, 127, 8):
        session.backspace()
    elif 32 <= key < 127:
        session.input_char(chr(key))


def _loop(screen, session: Session) -> int:
    try:
        curses.curs_set(0)
    except curses.error:
        # Cursor visibility is optional on some terminals.
        pass
    try:
        curses.set_escdelay(25)
    except curses.error:
        # Escape delay tuning is optional on some curses builds.
        pass
    screen.keypad(True)
    index = SessionIndex(Path.home())
    pulls = PullMonitor(session.project)
    pool = ThreadPoolExecutor(max_workers=1)
    control_pool = ThreadPoolExecutor(max_workers=1)
    stop = Event()
    pending = snapshot = None
    links = ()
    recent = []
    tasks = ()
    operation = None
    task_query = None
    task_refresh = 0.0

    def collect_sessions():
        result = index.refresh(stop)
        return result, associations(Path.home(), session.project, result.rows, stop)

    next_scan = 0.0
    attrs_theme: str | None = None
    attrs: dict[str, int] = {}
    try:
        while True:
            now = datetime.now(timezone.utc)
            session.tick(now)
            if operation is not None and operation.done():
                session.notice = render.sanitize(operation.result())
                operation = None
                next_scan = task_refresh = 0.0
            if attrs_theme != session.theme:
                attrs = _init_attrs(session.theme)
                attrs_theme = session.theme
            height, width = screen.getmaxyx()
            inner_width, inner_height = render.frame_inner_size(width, height)
            main_rows = render.main_height(inner_height, inner_width)
            data = session.visible_data()
            if session.active_area in ("agents", "flow", "dashboard"):
                if pending is not None and pending.done():
                    try:
                        updated, links = pending.result()
                        if snapshot is not None:
                            old = {item.id: item for item in snapshot.rows}
                            for item in updated.rows:
                                previous = old.get(item.id)
                                if not previous or item.stale or previous.stale:
                                    continue
                                if previous.state != item.state:
                                    recent.insert(0, f"{item.id}  {previous.state} -> {item.state}")
                                if previous.compactions < item.compactions:
                                    recent.insert(0, f"{item.id}  Context compacted")
                            del recent[5:]
                        snapshot = updated
                    except Exception:
                        LOGGER.error("Agent observation failed")
                        snapshot, links = Snapshot((), True), ()
                    session.observe_agents(snapshot)
                    pending = None
                    next_scan = monotonic() + 30
                if session.active_area == "dashboard" and snapshot is None and pending is None:
                    runs = Path.home() / "Library/Application Support/sek/runtime"
                    if monotonic() >= next_scan and not any(runs.glob("run-*.json")):
                        next_scan = monotonic() + 5
                if pending is None and (monotonic() >= next_scan or (
                        session.active_area == "agents" and snapshot is None)):
                    pending = pool.submit(collect_sessions)
                data = dict(data, links=links, recent=recent, observations=snapshot, scanning=pending is not None,
                            agent_id=session.agent_id, agent_detail=session.agent_detail)
            if session.active_area == "timeline":
                if task_query is not None and task_query.done():
                    try:
                        tasks = task_query.result()
                    except (OSError, ValueError):
                        tasks = ()
                        session.notice = "Handoff timeline unavailable"
                    task_query = None
                    task_refresh = monotonic() + 5
                if task_query is None and monotonic() >= task_refresh:
                    from ..runtime.handoff import timeline
                    task_query = pool.submit(timeline, Path.home(), session.project)
                data = dict(data, handoffs=tasks)
            left_width, right_width = render.column_widths(inner_width)
            pane_width = right_width if left_width else inner_width
            dashboard = session.active_area == "dashboard"
            full_dashboard = dashboard and monitor.enabled(data, width, height, session.error)
            session.pull_view = None
            if full_dashboard and not session.scroll and session.selected_slug and (
                session.detail_tab == "pull-request" or (
                    session.detail_tab == "overview" and not session.feature_id and not session.selected_stage
                )
            ):
                session.pull_view = pulls.view(
                    session.selected_workspace() or {}, session.pull_overrides.get(session.selected_slug),
                    now, refresh=session.refresh_pull,
                )
                session.refresh_pull = False
            if dashboard:
                if not full_dashboard:
                    if session.feature_id or session.focus == "roles":
                        session.reset_ticket()
                    if session.detail_tab != "overview":
                        session.switch_tab("overview")
                pane_width = inner_width
                main_rows = (inner_height - 2 if full_dashboard
                             else render.dashboard_pane_height(len(data["workspaces"]), inner_height))
            if session.scroll:
                body = render.view_body_lines(
                    data,
                    session.selected_slug,
                    area=session.active_area,
                    width=pane_width,
                    dashboard_height=0 if full_dashboard else main_rows,
                    sort_by_time=session.sort_by_time,
                    board_selection=session.board_selection(),
                    error=session.error,
                    now=now,
                    selected_ticket=session.selected_ticket_id,
                )
                if full_dashboard:
                    session.scroll = min(session.scroll, 1 + max(0, len(body) - main_rows))
                else:
                    session.clamp_scroll(render.view_rows(main_rows, session.active_area), len(body))
            prompt = (
                (session.mode, session.input_text)
                if session.mode in ("filter", "command")
                else None
            )
            lines = render.render_screen(
                data,
                project=session.project,
                selected_slug=session.selected_slug,
                scroll=session.scroll,
                error=session.error,
                width=width,
                height=height,
                active_area=session.active_area,
                board_selection=session.board_selection(),
                filter_text=session.filter,
                notice=session.notice,
                prompt=prompt,
                loaded_at=session.loaded_at,
                now=now,
                selected_ticket=session.selected_ticket_id,
                focus=session.focus,
                sort_by_time=session.sort_by_time,
                feature_id=session.feature_id,
                selected_stage=session.selected_stage,
                role_page=session.role_page,
                detail_tab=session.detail_tab,
                document_index=session.document_index,
                pull_view=session.pull_view,
            )
            modal: list[list[render.Span]] | None = None
            confirm_visible = False
            if session.mode == "confirm-control" and session.control:
                rows = []
                for value in (session.control.effect, str(session.project), session.control.target):
                    text = render.sanitize(value)
                    while text:
                        chunk = text[:max(1, min(30, (width - 6) // 2))]
                        rows.append([render.Span(chunk)])
                        text = text[len(chunk):]
                rows.append([render.Span("Y confirm / Esc cancel", "accent")])
                confirm_visible = width >= 32 and len(rows) + 2 <= height and operation is None
                if not confirm_visible:
                    message = "Operation pending" if operation else "Resize or press Esc"
                    rows = [[render.Span(message, "muted")]]
                modal = render.modal_box_lines("Confirm operation", rows, width)
            elif session.mode == "help":
                modal = render.modal_box_lines(
                    "Shortcuts", render.help_lines(), width
                )
            elif session.mode == "theme-select":
                modal = render.modal_box_lines(
                    "Themes",
                    render.theme_selector_lines(
                        session.theme,
                        max_rows=max(1, height - 4),
                    ),
                    width,
                )
            _draw(screen, lines, width, height, attrs)
            if modal:
                modal_width = max(
                    (sum(render.display_width(span.text) for span in line) for line in modal),
                    default=0,
                )
                modal_height = len(modal)
                start_col = max(0, (width - modal_width) // 2)
                start_row = max(0, (height - modal_height) // 2)
                _draw_lines(
                    screen,
                    modal,
                    attrs,
                    width=modal_width,
                    start_row=start_row,
                    start_col=start_col,
                )
                screen.refresh()
            delay = session.poll_delay(now)
            if session.active_area in ("agents", "flow", "dashboard"):
                scanning = pending or (session.pull_view and pulls.pending)
                delay = min(delay if delay is not None else 1, 0.2 if scanning else 1)
            if session.active_area == "timeline":
                delay = min(delay if delay is not None else 1, 0.2 if task_query else 1)
            if operation is not None:
                delay = min(0.2, delay if delay is not None else 1)
            screen.timeout(
                -1 if delay is None else max(0, int(delay * 1000) + 1)
            )
            try:
                key = screen.getch()
            except KeyboardInterrupt:
                return 0
            if session.mode != "normal":
                if confirm_visible and key == ord("Y"):
                    operation = control_pool.submit(controls.execute, session.control, session.project)
                    session.cancel_modal()
                    session.notice = "Operation pending"
                    continue
                _handle_modal_key(session, key)
                if session.quit_requested:
                    return 0
                continue
            action = _map_key(key)
            if action is None:
                continue
            if action != "quit":
                session.notice = ""
            if action == "quit":
                return 0
            if action == "refresh" and session.active_area == "agents":
                next_scan = 0.0
            elif action == "refresh":
                session.run_command("refresh")
            elif action == "follow-agent" and session.active_area in ("agents", "flow", "dashboard"):
                session.follow_agent(links)
            elif action == "toggle-flow":
                session.toggle_flow()
            elif action and action.startswith("area-"):
                session.set_area(action[len("area-") :])
            elif action == "next-area":
                if session.active_area == "dashboard":
                    session.toggle_focus()
                else:
                    session.cycle_area(1)
            elif action == "prev-area":
                if session.active_area == "dashboard":
                    session.toggle_focus()
                else:
                    session.cycle_area(-1)
            elif action == "home":
                session.focus_blocker()
            elif action == "down":
                session.move_vertical(1)
            elif action == "up":
                session.move_vertical(-1)
            elif action == "left":
                session.move_horizontal(-1)
            elif action == "right":
                session.move_horizontal(1)
            elif action in ("prev-tab", "next-tab") and full_dashboard:
                session.cycle_tab(1 if action == "next-tab" else -1)
            elif action == "feature" and full_dashboard:
                session.cycle_feature()
            elif action == "roles" and full_dashboard:
                session.toggle_roles()
            elif action == "pull-request" and full_dashboard:
                session.switch_tab("overview" if session.detail_tab == "pull-request" else "pull-request")
            elif action in ("review", "evidence") and full_dashboard:
                session.toggle_review(ticket=action == "evidence")
            elif action == "sort" and full_dashboard:
                session.toggle_sort()
            elif action == "page-down":
                if session.feature_id:
                    session.reset_ticket()
                if full_dashboard and (session.detail_tab != "overview" or session.focus == "roles"):
                    session.switch_tab("overview")
                session.scroll_by(1, 1 if full_dashboard and not session.scroll else main_rows - 1)
            elif action == "page-up":
                if full_dashboard and session.scroll > 1:
                    session.scroll = max(1, session.scroll - main_rows + 1)
                else:
                    session.scroll_by(-1, main_rows - 1)
            elif action == "start-command":
                session.start_command()
            elif action == "start-filter":
                session.start_filter()
            elif action == "help":
                session.show_help()
            elif action == "escape":
                if dashboard and session.focus == "roles":
                    session.toggle_roles()
                elif dashboard and (session.scroll or session.detail_tab != "overview"):
                    session.switch_tab("overview")
                elif dashboard and session.feature_id:
                    session.reset_ticket()
                else:
                    session.clear_filter()
            elif action == "open" and (not dashboard or full_dashboard):
                session.open_selection()
            elif key == curses.KEY_RESIZE:
                continue
            if session.quit_requested:
                return 0
    finally:
        stop.set()
        pool.shutdown(wait=False, cancel_futures=True)
        control_pool.shutdown(wait=False, cancel_futures=True)
        try:
            curses.curs_set(1)
        except curses.error:
            # Cursor visibility is best effort on leave.
            pass


def run(project: Path, loader: Callable[[Path], dict] | None = None) -> int:
    session = Session(project, loader)
    try:
        return int(curses.wrapper(lambda screen: _loop(screen, session)))
    except KeyboardInterrupt:
        return 0
    except Exception:
        LOGGER.exception("TUI failed for %s", project)
        return 1
