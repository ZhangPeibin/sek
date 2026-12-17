"""Curses application loop for the planning tracker TUI."""

from __future__ import annotations

import curses
import logging
from pathlib import Path
from typing import Callable

from . import render
from .state import Session

LOGGER = logging.getLogger(__name__)


def _init_attrs() -> dict[str, int]:
    attrs: dict[str, int] = {
        "plain": 0,
        "bold": curses.A_BOLD,
        "title": curses.A_BOLD,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "muted": curses.A_DIM,
        "border": curses.A_DIM,
        "accent": curses.A_BOLD,
        "error": curses.A_BOLD,
        "green": 0,
        "blue": 0,
        "yellow": 0,
        "red": 0,
        "gray": curses.A_DIM,
    }
    if not curses.has_colors():
        return attrs
    try:
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            # Default background is optional and unsupported on some terminals.
            pass
        colors = [
            ("green", curses.COLOR_GREEN),
            ("blue", curses.COLOR_BLUE),
            ("yellow", curses.COLOR_YELLOW),
            ("red", curses.COLOR_RED),
            ("gray", curses.COLOR_WHITE),
        ]
        for pair, (name, color) in enumerate(colors, start=1):
            try:
                curses.init_pair(pair, color, -1)
            except curses.error:
                continue
            attrs[name] = curses.color_pair(pair)
        attrs["gray"] |= curses.A_DIM
        attrs["error"] = curses.A_BOLD | attrs.get("red", 0)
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
    if key in (curses.KEY_UP, ord("k"), ord("K")):
        return "up"
    if key in (curses.KEY_DOWN, ord("j"), ord("J")):
        return "down"
    if key == curses.KEY_PPAGE:
        return "page-up"
    if key == curses.KEY_NPAGE:
        return "page-down"
    return None


def _draw(screen, lines: list[list[render.Span]], width: int, height: int, attrs: dict[str, int]) -> None:
    screen.erase()
    for row, line in enumerate(lines[:height]):
        column = 0
        for span in line:
            if column >= width or not span.text:
                break
            attr = attrs.get(span.style, 0)
            try:
                screen.addstr(row, column, span.text, attr)
            except curses.error:
                # Writing the lower-right cell can fail after the text is drawn.
                pass
            column += render.display_width(span.text)
    screen.refresh()


def _loop(screen, session: Session) -> int:
    try:
        curses.curs_set(0)
    except curses.error:
        # Cursor visibility is optional on some terminals.
        pass
    screen.keypad(True)
    attrs = _init_attrs()
    try:
        while True:
            height, width = screen.getmaxyx()
            main_rows = render.main_height(height, width)
            left_width, right_width = render.panel_widths(width)
            content_width = right_width if left_width else width
            if session.view == "graph":
                content = render.graph_lines(
                    session.data,
                    session.selected_slug,
                    error=session.error,
                    width=content_width,
                )
            else:
                content = render.detail_lines(
                    session.data,
                    session.selected_slug,
                    error=session.error,
                    width=content_width,
                )
            session.clamp_scroll(main_rows, len(content))
            lines = render.render_screen(
                session.data,
                project=session.project,
                selected_slug=session.selected_slug,
                scroll=session.active_scroll(),
                error=session.error,
                width=width,
                height=height,
                view=session.view,
            )
            _draw(screen, lines, width, height, attrs)
            try:
                key = screen.getch()
            except KeyboardInterrupt:
                return 0
            action = _map_key(key)
            if action == "quit":
                return 0
            if action == "refresh":
                session.refresh()
            elif action == "toggle-view":
                session.toggle_view()
            elif action == "down":
                session.move_selection(1)
            elif action == "up":
                session.move_selection(-1)
            elif action == "page-down":
                session.scroll_by(1, max(1, main_rows - 1))
            elif action == "page-up":
                session.scroll_by(-1, max(1, main_rows - 1))
            elif key == curses.KEY_RESIZE:
                continue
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
