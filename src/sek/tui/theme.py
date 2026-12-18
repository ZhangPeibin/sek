"""Color themes and semantic tokens for the planning tracker TUI.

Rendering returns token names such as ``green``, ``accent`` or ``grad1``.
This module maps those tokens to terminal colors, so a theme change never
touches the screen code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_THEME = "linear"
ENV_THEME = "SEK_TUI_THEME"

COLOR_TOKENS = (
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
    "grad1",
    "grad2",
    "grad3",
    "grad4",
    "grad5",
    "pill_green",
    "pill_yellow",
    "pill_red",
    "pill_blue",
    "pill_gray",
)
PILL_TOKENS = (
    "pill_green",
    "pill_yellow",
    "pill_red",
    "pill_blue",
    "pill_gray",
)
TOKENS = COLOR_TOKENS


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    palette: dict[str, str]


def _pills(green: str, yellow: str, red: str, blue: str, gray: str) -> dict[str, str]:
    return {
        "pill_green": green,
        "pill_yellow": yellow,
        "pill_red": red,
        "pill_blue": blue,
        "pill_gray": gray,
    }


THEMES: dict[str, Theme] = {
    "linear": Theme(
        name="linear",
        label="Linear",
        palette={
            "green": "#63d39b",
            "yellow": "#ffd166",
            "red": "#ff6b6b",
            "blue": "#6fc7e8",
            "accent": "#a8b3ff",
            "muted": "#b6bcc8",
            "border": "#5c6578",
            "divider": "#454e61",
            "gray": "#9aa2b1",
            "tab": "#c2c8d4",
            "tab_active": "#b8c0ff",
            "grad1": "#7b84ff",
            "grad2": "#8b96ff",
            "grad3": "#67c7e8",
            "grad4": "#5fd39a",
            "grad5": "#8ef0b0",
            **_pills("#63d39b", "#ffd166", "#ff6b6b", "#6fc7e8", "#b6bcc8"),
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
            "muted": "#b4b9d0",
            "border": "#5a6078",
            "divider": "#444a60",
            "gray": "#9aa0b8",
            "tab": "#c0c5da",
            "tab_active": "#d7b8ff",
            "grad1": "#cba6f7",
            "grad2": "#89b4fa",
            "grad3": "#74c7ec",
            "grad4": "#94e2d5",
            "grad5": "#a6e3a1",
            **_pills("#a6e3a1", "#f9e2af", "#f38ba8", "#89b4fa", "#b4b9d0"),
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
            "muted": "#f0f0f0",
            "border": "#ffffff",
            "divider": "#d0d0d0",
            "gray": "#dcdcdc",
            "tab": "#f0f0f0",
            "tab_active": "#ffff00",
            "grad1": "#ff00ff",
            "grad2": "#00ffff",
            "grad3": "#00ff00",
            "grad4": "#ffff00",
            "grad5": "#ffffff",
            **_pills("#00ff00", "#ffff00", "#ff0000", "#00ffff", "#f0f0f0"),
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
            "muted": "#d0d0d0",
            "border": "#808080",
            "divider": "#5a5a5a",
            "gray": "#b4b4b4",
            "tab": "#d0d0d0",
            "tab_active": "#7cc6f2",
            "grad1": "#0072b2",
            "grad2": "#56b4e9",
            "grad3": "#009e73",
            "grad4": "#f0e442",
            "grad5": "#e69f00",
            **_pills("#009e73", "#e69f00", "#d55e00", "#56b4e9", "#b4b4b4"),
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
    "grad1": "magenta",
    "grad2": "magenta",
    "grad3": "cyan",
    "grad4": "green",
    "grad5": "green",
    "pill_green": "green",
    "pill_yellow": "yellow",
    "pill_red": "red",
    "pill_blue": "cyan",
    "pill_gray": "white",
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
