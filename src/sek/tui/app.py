"""Curses application loop for the planning tracker TUI."""

from __future__ import annotations

import curses
import logging
import os
import time
from pathlib import Path
from typing import Callable

from . import render, theme
from .state import Session

LOGGER = logging.getLogger(__name__)


def _init_attrs(theme_name: str | None = None) -> dict[str, int]:
    attrs: dict[str, int] = {
        "plain": 0,
        "bold": curses.A_BOLD,
        "title": curses.A_BOLD,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "muted": curses.A_DIM,
        "border": curses.A_DIM,
        "divider": curses.A_DIM,
        "accent": curses.A_BOLD,
        "error": curses.A_BOLD,
        "tab": curses.A_DIM,
        "tab_active": curses.A_BOLD | curses.A_UNDERLINE,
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
        for index, token in enumerate(theme.TOKENS, start=1):
            if supports_256:
                color = theme.color_index(chosen.palette[token])
            else:
                color = color_constants.get(token, curses.COLOR_WHITE)
            try:
                if token in theme.PILL_TOKENS:
                    curses.init_pair(index, curses.COLOR_BLACK, color)
                else:
                    curses.init_pair(index, color, -1)
            except curses.error:
                continue
            pair = curses.color_pair(index)
            if token == "accent":
                attrs[token] = pair | curses.A_BOLD
            elif token == "tab_active":
                attrs[token] = pair | curses.A_BOLD | curses.A_UNDERLINE
            elif token in theme.PILL_TOKENS or token.startswith("grad"):
                attrs[token] = pair | curses.A_BOLD
            else:
                attrs[token] = pair
        attrs["title"] = attrs["accent"] | curses.A_BOLD
        attrs["error"] = attrs["red"] | curses.A_BOLD
    except curses.error:
        # Color setup is best effort; plain attributes still render the screen.
        pass
    return attrs


def _map_key(key: int) -> str | None:
    if key in (ord("q"), ord("Q"), 3):
        return "quit"
    if key in (ord("g"), ord("G")):
        return "toggle-view"
    if key in (ord("r"), ord("R")):
        return "refresh"
    if key in (ord("a"), ord("A")):
        return "toggle-auto"
    if key in (curses.KEY_UP, ord("k"), ord("K")):
        return "up"
    if key in (curses.KEY_DOWN, ord("j"), ord("J")):
        return "down"
    if key in (curses.KEY_LEFT, ord("h"), ord("H")):
        return "left"
    if key in (curses.KEY_RIGHT, ord("l"), ord("L")):
        return "right"
    if key == curses.KEY_PPAGE:
        return "page-up"
    if key == curses.KEY_NPAGE:
        return "page-down"
    if key == 9:
        return "next-view"
    if key in (curses.KEY_BTAB, 353):
        return "prev-view"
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
    views = {
        ord("1"): "overview",
        ord("2"): "tracking",
        ord("3"): "board",
        ord("4"): "timeline",
        ord("5"): "graph",
    }
    if key in views:
        return f"view-{views[key]}"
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
            if column >= start_col + width or not span.text:
                break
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
    if session.mode == "help":
        if key in (27, ord("?"), ord("q"), ord("Q"), 3):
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
    screen.keypad(True)
    try:
        screen.timeout(200)
    except curses.error:
        # Input timeout is optional; without it only manual refresh runs.
        pass
    last_refresh = time.monotonic()
    attrs_theme: str | None = None
    attrs: dict[str, int] = {}
    try:
        while True:
            if attrs_theme != session.theme:
                attrs = _init_attrs(session.theme)
                attrs_theme = session.theme
            height, width = screen.getmaxyx()
            main_rows = render.main_height(height, width)
            framed = session.view in ("tracking", "graph")
            left_width, right_width = render.panel_widths(width) if framed else (0, width)
            content_width = right_width if left_width else width
            data = session.visible_data()
            content = render.content_lines(
                session.view,
                data,
                session.selected_slug,
                error=session.error,
                width=content_width,
                board_selection=session.board_selection(),
            )
            session.clamp_scroll(main_rows, len(content))
            lines = render.render_screen(
                data,
                project=session.project,
                selected_slug=session.selected_slug,
                scroll=session.active_scroll(),
                error=session.error,
                width=width,
                height=height,
                view=session.view,
                board_selection=session.board_selection(),
                filter_text=session.filter,
                notice=session.notice,
                auto_refresh=session.auto_refresh,
                refresh_interval=session.refresh_interval,
            )
            modal: list[list[render.Span]] | None = None
            if session.mode == "help":
                modal = render.modal_box_lines(
                    "Shortcuts", render.help_lines(), width
                )
            elif session.mode in ("filter", "command") and lines:
                lines[-1] = render.clip_spans(
                    render.prompt_line(session.mode, session.input_text), width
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
            try:
                key = screen.getch()
            except KeyboardInterrupt:
                return 0
            if key == -1:
                now = time.monotonic()
                if (
                    session.auto_refresh
                    and now - last_refresh >= session.refresh_interval
                ):
                    session.refresh()
                    last_refresh = now
                continue
            if session.mode != "normal":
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
            if action == "refresh":
                session.refresh()
                last_refresh = time.monotonic()
            elif action == "toggle-auto":
                session.toggle_auto_refresh()
                last_refresh = time.monotonic()
            elif action == "toggle-view":
                session.toggle_view()
            elif action and action.startswith("view-"):
                session.set_view(action[len("view-") :])
            elif action == "next-view":
                session.cycle_view(1)
            elif action == "prev-view":
                session.cycle_view(-1)
            elif action == "down":
                session.move_vertical(1)
            elif action == "up":
                session.move_vertical(-1)
            elif action == "left":
                session.move_horizontal(-1)
            elif action == "right":
                session.move_horizontal(1)
            elif action == "page-down":
                session.scroll_by(1, max(1, main_rows - 1))
            elif action == "page-up":
                session.scroll_by(-1, max(1, main_rows - 1))
            elif action == "start-command":
                session.start_command()
            elif action == "start-filter":
                session.start_filter()
            elif action == "help":
                session.show_help()
            elif action == "escape":
                session.clear_filter()
            elif action == "open":
                session.open_selection()
            elif key == curses.KEY_RESIZE:
                continue
            if session.quit_requested:
                return 0
    finally:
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
