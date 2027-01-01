"""Color themes and semantic tokens for the planning tracker TUI.

Rendering returns token names such as ``green``, ``accent`` or ``grad1``.
This module maps those tokens to terminal colors, so a theme change never
touches the screen code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from .. import config
from ..errors import SekError

DEFAULT_THEME = "sek_dark"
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
    "area_workspaces",
    "area_board",
    "area_timeline",
    "area_flow",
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
    background: str
    foreground: str
    selection: str


def _theme(
    name: str,
    label: str,
    background: str,
    foreground: str,
    *,
    green: str,
    yellow: str,
    red: str,
    blue: str,
    accent: str,
    muted: str,
    border: str,
    divider: str,
    gray: str,
    tab: str,
    tab_active: str,
    workspaces: str,
    board: str,
    timeline: str,
    flow: str,
    grads: tuple[str, str, str, str, str],
    pills: tuple[str, str, str, str, str] | None = None,
    selection: str | None = None,
) -> Theme:
    pill_colors = pills or (green, yellow, red, blue, gray)
    palette = {
        "green": green,
        "yellow": yellow,
        "red": red,
        "blue": blue,
        "accent": accent,
        "muted": muted,
        "border": border,
        "divider": divider,
        "gray": gray,
        "tab": tab,
        "tab_active": tab_active,
        "area_workspaces": workspaces,
        "area_board": board,
        "area_timeline": timeline,
        "area_flow": flow,
        "grad1": grads[0],
        "grad2": grads[1],
        "grad3": grads[2],
        "grad4": grads[3],
        "grad5": grads[4],
        "pill_green": pill_colors[0],
        "pill_yellow": pill_colors[1],
        "pill_red": pill_colors[2],
        "pill_blue": pill_colors[3],
        "pill_gray": pill_colors[4],
    }
    return Theme(name, label, palette, background, foreground, selection or divider)


# The monitor uses extra shades for its two plots on SEK Dark. Other
# themes map them to their own existing semantic colors.
MONITOR_SHADES = {
    "dev_low": ("grad3", "#28a490"),
    "dev_high": ("green", "#abed8a"),
    "check_low": ("blue", "#448bcb"),
    "check": ("blue", "#75bcff"),
    "check_high": ("area_flow", "#d9a2ff"),
}
MONITOR_SELECTION = {
    "monitor_focus": "#111720",
    "focus_dev": "#005f5f",
    "focus_check": "#005faf",
}


THEMES: dict[str, Theme] = {
    "tokyo_night_day": _theme(
        "tokyo_night_day",
        "Tokyo Night Day",
        "#e1e2e7",
        "#3760bf",
        green="#587539",
        yellow="#8c6c3e",
        red="#f52a65",
        blue="#2e7de9",
        accent="#9854f1",
        muted="#6172b0",
        border="#a8aecb",
        divider="#c4c8da",
        gray="#848cb5",
        tab="#6172b0",
        tab_active="#2e7de9",
        workspaces="#2e7de9",
        board="#b15c00",
        timeline="#387068",
        flow="#9854f1",
        grads=("#2e7de9", "#007197", "#387068", "#587539", "#8c6c3e"),
    ),
    "tokyo_night": _theme(
        "tokyo_night",
        "Tokyo Night",
        "#1a1b26",
        "#c0caf5",
        green="#9ece6a",
        yellow="#e0af68",
        red="#f7768e",
        blue="#7aa2f7",
        accent="#bb9af7",
        muted="#737aa2",
        border="#545c7e",
        divider="#3b4261",
        gray="#565f89",
        tab="#737aa2",
        tab_active="#7dcfff",
        workspaces="#7aa2f7",
        board="#ff9e64",
        timeline="#73daca",
        flow="#bb9af7",
        grads=("#7aa2f7", "#7dcfff", "#73daca", "#9ece6a", "#e0af68"),
    ),
    "linear": _theme(
        "linear",
        "Linear",
        "#0f1011",
        "#f7f8f8",
        green="#4cb782",
        yellow="#f2c94c",
        red="#eb5757",
        blue="#56b6c2",
        accent="#8b93f8",
        muted="#8a8f98",
        border="#3c4149",
        divider="#2c313a",
        gray="#8a8f98",
        tab="#8a8f98",
        tab_active="#a5b4fc",
        workspaces="#7c86ff",
        board="#f2c94c",
        timeline="#4cb782",
        flow="#a78bfa",
        grads=("#5e6ad2", "#7c86ff", "#56b6c2", "#4cb782", "#7ee787"),
    ),
    "catppuccin_mocha": _theme(
        "catppuccin_mocha",
        "Catppuccin Mocha",
        "#1e1e2e",
        "#cdd6f4",
        green="#a6e3a1",
        yellow="#f9e2af",
        red="#f38ba8",
        blue="#89b4fa",
        accent="#cba6f7",
        muted="#7f849c",
        border="#45475a",
        divider="#313244",
        gray="#6c7086",
        tab="#7f849c",
        tab_active="#cba6f7",
        workspaces="#89b4fa",
        board="#f9e2af",
        timeline="#a6e3a1",
        flow="#cba6f7",
        grads=("#cba6f7", "#89b4fa", "#74c7ec", "#94e2d5", "#a6e3a1"),
    ),
    "high_contrast": _theme(
        "high_contrast",
        "High contrast",
        "#000000",
        "#ffffff",
        green="#00ff00",
        yellow="#ffff00",
        red="#ff0000",
        blue="#00ffff",
        accent="#00ffff",
        muted="#d0d0d0",
        border="#ffffff",
        divider="#bcbcbc",
        gray="#d0d0d0",
        tab="#ffffff",
        tab_active="#ffff00",
        workspaces="#00ffff",
        board="#ffff00",
        timeline="#00ff00",
        flow="#ff00ff",
        grads=("#ff00ff", "#00ffff", "#00ff00", "#ffff00", "#ffffff"),
    ),
    "color_blind": _theme(
        "color_blind",
        "Color blind safe",
        "#000000",
        "#d0d0d0",
        green="#009e73",
        yellow="#e69f00",
        red="#d55e00",
        blue="#56b4e9",
        accent="#f0e442",
        muted="#a0a0a0",
        border="#5a5a5a",
        divider="#3a3a3a",
        gray="#a0a0a0",
        tab="#a0a0a0",
        tab_active="#56b4e9",
        workspaces="#56b4e9",
        board="#e69f00",
        timeline="#009e73",
        flow="#cc79a7",
        grads=("#0072b2", "#56b4e9", "#009e73", "#f0e442", "#e69f00"),
    ),
    "catppuccin_latte": _theme(
        "catppuccin_latte",
        "Catppuccin Latte",
        "#eff1f5",
        "#4c4f69",
        green="#40a02b",
        yellow="#df8e1d",
        red="#d20f39",
        blue="#1e66f5",
        accent="#8839ef",
        muted="#6c6f85",
        border="#bcc0cc",
        divider="#ccd0da",
        gray="#9ca0b0",
        tab="#6c6f85",
        tab_active="#1e66f5",
        workspaces="#1e66f5",
        board="#fe640b",
        timeline="#179299",
        flow="#8839ef",
        grads=("#1e66f5", "#209fb5", "#179299", "#40a02b", "#df8e1d"),
    ),
    "catppuccin_frappe": _theme(
        "catppuccin_frappe",
        "Catppuccin Frappe",
        "#303446",
        "#c6d0f5",
        green="#a6d189",
        yellow="#e5c890",
        red="#e78284",
        blue="#8caaee",
        accent="#ca9ee6",
        muted="#a5adce",
        border="#51576d",
        divider="#414559",
        gray="#737994",
        tab="#a5adce",
        tab_active="#8caaee",
        workspaces="#8caaee",
        board="#ef9f76",
        timeline="#81c8be",
        flow="#ca9ee6",
        grads=("#8caaee", "#85c1dc", "#81c8be", "#a6d189", "#e5c890"),
    ),
    "catppuccin_macchiato": _theme(
        "catppuccin_macchiato",
        "Catppuccin Macchiato",
        "#24273a",
        "#cad3f5",
        green="#a6da95",
        yellow="#eed49f",
        red="#ed8796",
        blue="#8aadf4",
        accent="#c6a0f6",
        muted="#a5adcb",
        border="#494d64",
        divider="#363a4f",
        gray="#6e738d",
        tab="#a5adcb",
        tab_active="#8aadf4",
        workspaces="#8aadf4",
        board="#f5a97f",
        timeline="#8bd5ca",
        flow="#c6a0f6",
        grads=("#8aadf4", "#7dc4e4", "#8bd5ca", "#a6da95", "#eed49f"),
    ),
    "dracula": _theme(
        "dracula",
        "Dracula",
        "#282a36",
        "#f8f8f2",
        green="#50fa7b",
        yellow="#f1fa8c",
        red="#ff5555",
        blue="#8be9fd",
        accent="#bd93f9",
        muted="#6272a4",
        border="#44475a",
        divider="#383a4a",
        gray="#6272a4",
        tab="#6272a4",
        tab_active="#8be9fd",
        workspaces="#8be9fd",
        board="#ffb86c",
        timeline="#50fa7b",
        flow="#ff79c6",
        grads=("#bd93f9", "#8be9fd", "#50fa7b", "#f1fa8c", "#ffb86c"),
    ),
    "nord": _theme(
        "nord",
        "Nord",
        "#2e3440",
        "#d8dee9",
        green="#a3be8c",
        yellow="#ebcb8b",
        red="#bf616a",
        blue="#88c0d0",
        accent="#b48ead",
        muted="#81a1c1",
        border="#3b4252",
        divider="#434c5e",
        gray="#4c566a",
        tab="#81a1c1",
        tab_active="#88c0d0",
        workspaces="#81a1c1",
        board="#d08770",
        timeline="#a3be8c",
        flow="#b48ead",
        grads=("#5e81ac", "#88c0d0", "#8fbcbb", "#a3be8c", "#ebcb8b"),
        pills=("#a3be8c", "#ebcb8b", "#bf616a", "#88c0d0", "#81a1c1"),
    ),
    "gruvbox_dark": _theme(
        "gruvbox_dark",
        "Gruvbox Dark",
        "#282828",
        "#ebdbb2",
        green="#b8bb26",
        yellow="#fabd2f",
        red="#fb4934",
        blue="#83a598",
        accent="#d3869b",
        muted="#a89984",
        border="#504945",
        divider="#3c3836",
        gray="#928374",
        tab="#bdae93",
        tab_active="#fabd2f",
        workspaces="#83a598",
        board="#fe8019",
        timeline="#b8bb26",
        flow="#d3869b",
        grads=("#83a598", "#8ec07c", "#b8bb26", "#fabd2f", "#fe8019"),
    ),
    "one_dark": _theme(
        "one_dark",
        "One Dark",
        "#282c34",
        "#abb2bf",
        green="#98c379",
        yellow="#e5c07b",
        red="#e06c75",
        blue="#61afef",
        accent="#c678dd",
        muted="#7f848e",
        border="#3e4451",
        divider="#353b45",
        gray="#5c6370",
        tab="#7f848e",
        tab_active="#61afef",
        workspaces="#61afef",
        board="#d19a66",
        timeline="#98c379",
        flow="#c678dd",
        grads=("#61afef", "#56b6c2", "#98c379", "#e5c07b", "#d19a66"),
    ),
    "solarized_light": _theme(
        "solarized_light",
        "Solarized Light",
        "#fdf6e3",
        "#657b83",
        green="#859900",
        yellow="#b58900",
        red="#dc322f",
        blue="#268bd2",
        accent="#6c71c4",
        muted="#93a1a1",
        border="#93a1a1",
        divider="#eee8d5",
        gray="#93a1a1",
        tab="#586e75",
        tab_active="#268bd2",
        workspaces="#268bd2",
        board="#cb4b16",
        timeline="#2aa198",
        flow="#d33682",
        grads=("#268bd2", "#2aa198", "#859900", "#b58900", "#cb4b16"),
        pills=("#859900", "#b58900", "#dc322f", "#268bd2", "#586e75"),
    ),
    "solarized_dark": _theme(
        "solarized_dark",
        "Solarized Dark",
        "#002b36",
        "#93a1a1",
        green="#859900",
        yellow="#b58900",
        red="#dc322f",
        blue="#268bd2",
        accent="#6c71c4",
        muted="#657b83",
        border="#586e75",
        divider="#073642",
        gray="#586e75",
        tab="#839496",
        tab_active="#268bd2",
        workspaces="#268bd2",
        board="#cb4b16",
        timeline="#2aa198",
        flow="#d33682",
        grads=("#268bd2", "#2aa198", "#859900", "#b58900", "#cb4b16"),
        pills=("#859900", "#b58900", "#dc322f", "#268bd2", "#586e75"),
    ),
    "rose_pine_moon": _theme(
        "rose_pine_moon",
        "Rosé Pine Moon",
        "#232136",
        "#e0def4",
        green="#9ccfd8",
        yellow="#f6c177",
        red="#eb6f92",
        blue="#3e8fb0",
        accent="#c4a7e7",
        muted="#908caa",
        border="#393552",
        divider="#2a273f",
        gray="#6e6a86",
        tab="#908caa",
        tab_active="#9ccfd8",
        workspaces="#3e8fb0",
        board="#f6c177",
        timeline="#9ccfd8",
        flow="#c4a7e7",
        grads=("#3e8fb0", "#9ccfd8", "#c4a7e7", "#eb6f92", "#f6c177"),
    ),
    "rose_pine_dawn": _theme(
        "rose_pine_dawn",
        "Rosé Pine Dawn",
        "#faf4ed",
        "#575279",
        green="#56949f",
        yellow="#ea9d34",
        red="#b4637a",
        blue="#286983",
        accent="#907aa9",
        muted="#797593",
        border="#f2e9e1",
        divider="#f2e9e1",
        gray="#9893a5",
        tab="#797593",
        tab_active="#286983",
        workspaces="#286983",
        board="#ea9d34",
        timeline="#56949f",
        flow="#907aa9",
        grads=("#286983", "#56949f", "#907aa9", "#b4637a", "#ea9d34"),
        pills=("#56949f", "#ea9d34", "#b4637a", "#286983", "#797593"),
    ),
    "github_light": _theme(
        "github_light",
        "GitHub Light",
        "#ffffff",
        "#1f2328",
        green="#1a7f37",
        yellow="#9a6700",
        red="#cf222e",
        blue="#0969da",
        accent="#8250df",
        muted="#656d76",
        border="#d0d7de",
        divider="#d8dee4",
        gray="#6e7781",
        tab="#57606a",
        tab_active="#0969da",
        workspaces="#0969da",
        board="#bc4c00",
        timeline="#1a7f37",
        flow="#8250df",
        grads=("#0969da", "#1b7c83", "#1a7f37", "#9a6700", "#bc4c00"),
        pills=("#1a7f37", "#9a6700", "#cf222e", "#0969da", "#6e7781"),
    ),
    "github_dark": _theme(
        "github_dark",
        "GitHub Dark",
        "#0d1117",
        "#e6edf3",
        green="#3fb950",
        yellow="#d29922",
        red="#f85149",
        blue="#58a6ff",
        accent="#bc8cff",
        muted="#8b949e",
        border="#30363d",
        divider="#21262d",
        gray="#6e7681",
        tab="#8b949e",
        tab_active="#58a6ff",
        workspaces="#58a6ff",
        board="#f0883e",
        timeline="#3fb950",
        flow="#bc8cff",
        grads=("#58a6ff", "#79c0ff", "#3fb950", "#d29922", "#f0883e"),
    ),
    "sek_dark": _theme(
        "sek_dark",
        "SEK Dark",
        "#111720",
        "#d4deeb",
        green="#79d7a3",
        yellow="#e7bd70",
        red="#f28b92",
        blue="#70d5e9",
        accent="#70d5e9",
        muted="#79889d",
        border="#344050",
        divider="#465468",
        gray="#79889d",
        tab="#79889d",
        tab_active="#70d5e9",
        workspaces="#70d5e9",
        board="#e7bd70",
        timeline="#79d7a3",
        flow="#c4a7e7",
        grads=("#70d5e9", "#70d5e9", "#79d7a3", "#79d7a3", "#79d7a3"),
        selection="#23374a",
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
    "area_workspaces": "blue",
    "area_board": "yellow",
    "area_timeline": "green",
    "area_flow": "magenta",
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
_UNSET = object()


def theme_names() -> tuple[str, ...]:
    return tuple(THEMES)


def resolve(name: str | None) -> Theme | None:
    if not name:
        return None
    return THEMES.get(name.strip().lower())


def default_theme(
    environ: dict[str, str] | None = None,
    saved: str | None = None,
) -> str:
    env = os.environ if environ is None else environ
    name = str(env.get(ENV_THEME, "") or "").strip().lower()
    if name:
        return name if name in THEMES else DEFAULT_THEME
    if isinstance(saved, str):
        saved_name = saved.strip().lower()
        if saved_name in THEMES:
            return saved_name
    return DEFAULT_THEME


def startup_theme(
    environ: dict[str, str] | None = None,
    saved: str | None | object = _UNSET,
) -> str:
    if saved is _UNSET:
        try:
            saved = config.load().theme
        except (SekError, OSError):
            saved = None
    return default_theme(environ, saved if isinstance(saved, str) else None)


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
