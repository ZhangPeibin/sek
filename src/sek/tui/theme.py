"""Color themes and semantic tokens for the planning tracker TUI.

Rendering returns token names such as ``green`` or ``accent``. This module
maps those tokens to terminal colors, so a theme change never touches the
screen code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_THEME = "linear"
ENV_THEME = "SEK_TUI_THEME"

TOKENS = (
    "green",
    "yellow",
    "red",
    "blue",
    "accent",
    "muted",
    "border",
    "divider",
    "gray",
    "tab",
    "tab_active",
)


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    palette: dict[str, str]


THEMES: dict[str, Theme] = {
    "linear": Theme(
        name="linear",
        label="Linear",
        palette={
            "green": "#4cb782",
            "yellow": "#f2c94c",
            "red": "#eb5757",
            "blue": "#56b6c2",
            "accent": "#8b93f8",
            "muted": "#8a8f98",
            "border": "#3c4149",
            "divider": "#2c313a",
            "gray": "#8a8f98",
            "tab": "#8a8f98",
            "tab_active": "#a5b4fc",
        },
    ),
    "catppuccin_mocha": Theme(
        name="catppuccin_mocha",
        label="Catppuccin Mocha",
        palette={
            "green": "#a6e3a1",
            "yellow": "#f9e2af",
            "red": "#f38ba8",
            "blue": "#89b4fa",
            "accent": "#cba6f7",
            "muted": "#7f849c",
            "border": "#45475a",
            "divider": "#313244",
            "gray": "#6c7086",
            "tab": "#7f849c",
            "tab_active": "#cba6f7",
        },
    ),
    "high_contrast": Theme(
        name="high_contrast",
        label="High contrast",
        palette={
            "green": "#00ff00",
            "yellow": "#ffff00",
            "red": "#ff0000",
            "blue": "#00ffff",
            "accent": "#00ffff",
            "muted": "#d0d0d0",
            "border": "#ffffff",
            "divider": "#bcbcbc",
            "gray": "#d0d0d0",
            "tab": "#ffffff",
            "tab_active": "#ffff00",
        },
    ),
    "color_blind": Theme(
        name="color_blind",
        label="Color blind safe",
        palette={
            "green": "#009e73",
            "yellow": "#e69f00",
            "red": "#d55e00",
            "blue": "#56b4e9",
            "accent": "#f0e442",
            "muted": "#a0a0a0",
            "border": "#5a5a5a",
            "divider": "#3a3a3a",
            "gray": "#a0a0a0",
            "tab": "#a0a0a0",
            "tab_active": "#56b4e9",
        },
    ),
}

ANSI_FALLBACK = {
    "green": "green",
    "yellow": "yellow",
    "red": "red",
    "blue": "cyan",
    "accent": "magenta",
    "muted": "white",
    "border": "white",
    "divider": "white",
    "gray": "white",
    "tab": "white",
    "tab_active": "cyan",
}

_CUBE_LEVELS = (0, 95, 135, 175, 215, 255)


def theme_names() -> tuple[str, ...]:
    return tuple(THEMES)


def resolve(name: str | None) -> Theme | None:
    if not name:
        return None
    return THEMES.get(name.strip().lower())


def default_theme(environ: dict[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    name = str(env.get(ENV_THEME, "") or "").strip().lower()
    return name if name in THEMES else DEFAULT_THEME


def _parse_hex(color: str) -> tuple[int, int, int]:
    value = color.strip()
    if value.startswith("#"):
        value = value[1:]
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        return (128, 128, 128)
    try:
        return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
    except ValueError:
        return (128, 128, 128)


def _nearest_level(value: int) -> int:
    return min(range(len(_CUBE_LEVELS)), key=lambda index: abs(_CUBE_LEVELS[index] - value))


def color_index(hex_color: str) -> int:
    """Map a hex color to the nearest xterm-256 palette index."""
    red, green, blue = _parse_hex(hex_color)
    ridx = _nearest_level(red)
    gidx = _nearest_level(green)
    bidx = _nearest_level(blue)
    cube = 16 + 36 * ridx + 6 * gidx + bidx
    cube_rgb = (_CUBE_LEVELS[ridx], _CUBE_LEVELS[gidx], _CUBE_LEVELS[bidx])
    cube_dist = sum((a - b) ** 2 for a, b in zip(cube_rgb, (red, green, blue)))
    average = (red + green + blue) / 3
    gray_step = max(0, min(23, round((average - 8) / 10)))
    gray_level = 8 + gray_step * 10
    gray_index = 232 + gray_step
    gray_dist = (gray_level - red) ** 2 + (gray_level - green) ** 2 + (gray_level - blue) ** 2
    return gray_index if gray_dist < cube_dist else cube
