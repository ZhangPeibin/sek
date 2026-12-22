from __future__ import annotations

import curses

from sek.tui import app, render, theme

EXISTING_THEMES = {
    "tokyo_night_day": "Tokyo Night Day",
    "tokyo_night": "Tokyo Night",
    "linear": "Linear",
    "catppuccin_mocha": "Catppuccin Mocha",
    "high_contrast": "High contrast",
    "color_blind": "Color blind safe",
}
NEW_THEMES = {
    "catppuccin_latte": "Catppuccin Latte",
    "catppuccin_frappe": "Catppuccin Frappe",
    "catppuccin_macchiato": "Catppuccin Macchiato",
    "dracula": "Dracula",
    "nord": "Nord",
    "gruvbox_dark": "Gruvbox Dark",
    "one_dark": "One Dark",
    "solarized_light": "Solarized Light",
    "solarized_dark": "Solarized Dark",
    "rose_pine_moon": "Rosé Pine Moon",
    "rose_pine_dawn": "Rosé Pine Dawn",
    "github_light": "GitHub Light",
    "github_dark": "GitHub Dark",
    "sek_dark": "SEK Dark",
}
LIGHT_THEMES = {
    "tokyo_night_day",
    "catppuccin_latte",
    "solarized_light",
    "rose_pine_dawn",
    "github_light",
}


def _brightness(color: str) -> int:
    value = color.lstrip("#")
    return sum(int(value[index : index + 2], 16) for index in (0, 2, 4))


def test_default_theme_reads_environment_and_saved_fallback() -> None:
    assert theme.default_theme({}) == "sek_dark"
    assert theme.default_theme({"SEK_TUI_THEME": "catppuccin_mocha"}) == "catppuccin_mocha"
    assert theme.default_theme({"SEK_TUI_THEME": "unknown"}) == "sek_dark"
    assert theme.default_theme({"SEK_TUI_THEME": "  Linear  "}) == "linear"
    assert theme.default_theme({}, saved="dracula") == "dracula"
    assert theme.default_theme({"SEK_TUI_THEME": "nord"}, saved="dracula") == "nord"
    assert (
        theme.default_theme({"SEK_TUI_THEME": "unknown"}, saved="dracula")
        == theme.DEFAULT_THEME
    )
    assert theme.default_theme({}, saved="unknown") == theme.DEFAULT_THEME
    assert theme.startup_theme({}, saved="nord") == "nord"
    assert (
        theme.startup_theme({"SEK_TUI_THEME": "unknown"}, saved="nord")
        == theme.DEFAULT_THEME
    )


def test_resolve_returns_theme_or_none() -> None:
    assert theme.resolve("tokyo_night_day").label == "Tokyo Night Day"
    assert theme.resolve("tokyo_night").label == "Tokyo Night"
    assert theme.resolve("linear").label == "Linear"
    assert theme.resolve("CATPPUCCIN_MOCHA").name == "catppuccin_mocha"
    assert theme.resolve("  Dracula  ").name == "dracula"
    assert theme.resolve("nope") is None
    assert theme.resolve("") is None
    assert theme.resolve(None) is None
    expected = {**EXISTING_THEMES, **NEW_THEMES}
    assert set(theme.theme_names()) == set(expected)
    for name, label in expected.items():
        assert theme.resolve(name).label == label


def test_every_theme_defines_every_token_and_ansi_fallback() -> None:
    for name in theme.theme_names():
        chosen = theme.THEMES[name]
        assert set(chosen.palette) == set(theme.TOKENS)
        assert chosen.background.startswith("#") and len(chosen.background) == 7
        assert chosen.foreground.startswith("#") and len(chosen.foreground) == 7
        for token in theme.TOKENS:
            color = chosen.palette[token]
            assert color.startswith("#") and len(color) == 7
            assert token in theme.ANSI_FALLBACK
        area_colors = {
            chosen.palette[f"area_{area}"]
            for area in ("workspaces", "board", "timeline", "flow")
        }
        assert len(area_colors) == 4


def test_theme_backgrounds_match_light_and_dark_classification() -> None:
    for name in theme.theme_names():
        chosen = theme.resolve(name)
        assert chosen is not None
        if name in LIGHT_THEMES:
            assert _brightness(chosen.background) > _brightness(chosen.foreground)
        else:
            assert _brightness(chosen.background) < _brightness(chosen.foreground)


def test_published_palettes_for_all_themes() -> None:
    expected = {
        "tokyo_night_day": ("#e1e2e7", "#3760bf", "#2e7de9", "#b15c00", "#387068", "#9854f1"),
        "tokyo_night": ("#1a1b26", "#c0caf5", "#7aa2f7", "#ff9e64", "#73daca", "#bb9af7"),
        "linear": ("#0f1011", "#f7f8f8", "#7c86ff", "#f2c94c", "#4cb782", "#a78bfa"),
        "catppuccin_mocha": ("#1e1e2e", "#cdd6f4", "#89b4fa", "#f9e2af", "#a6e3a1", "#cba6f7"),
        "high_contrast": ("#000000", "#ffffff", "#00ffff", "#ffff00", "#00ff00", "#ff00ff"),
        "color_blind": ("#000000", "#d0d0d0", "#56b4e9", "#e69f00", "#009e73", "#cc79a7"),
        "catppuccin_latte": ("#eff1f5", "#4c4f69", "#1e66f5", "#fe640b", "#179299", "#8839ef"),
        "catppuccin_frappe": ("#303446", "#c6d0f5", "#8caaee", "#ef9f76", "#81c8be", "#ca9ee6"),
        "catppuccin_macchiato": ("#24273a", "#cad3f5", "#8aadf4", "#f5a97f", "#8bd5ca", "#c6a0f6"),
        "dracula": ("#282a36", "#f8f8f2", "#8be9fd", "#ffb86c", "#50fa7b", "#ff79c6"),
        "nord": ("#2e3440", "#d8dee9", "#81a1c1", "#d08770", "#a3be8c", "#b48ead"),
        "gruvbox_dark": ("#282828", "#ebdbb2", "#83a598", "#fe8019", "#b8bb26", "#d3869b"),
        "one_dark": ("#282c34", "#abb2bf", "#61afef", "#d19a66", "#98c379", "#c678dd"),
        "solarized_light": ("#fdf6e3", "#657b83", "#268bd2", "#cb4b16", "#2aa198", "#d33682"),
        "solarized_dark": ("#002b36", "#93a1a1", "#268bd2", "#cb4b16", "#2aa198", "#d33682"),
        "rose_pine_moon": ("#232136", "#e0def4", "#3e8fb0", "#f6c177", "#9ccfd8", "#c4a7e7"),
        "rose_pine_dawn": ("#faf4ed", "#575279", "#286983", "#ea9d34", "#56949f", "#907aa9"),
        "github_light": ("#ffffff", "#1f2328", "#0969da", "#bc4c00", "#1a7f37", "#8250df"),
        "github_dark": ("#0d1117", "#e6edf3", "#58a6ff", "#f0883e", "#3fb950", "#bc8cff"),
        "sek_dark": ("#111720", "#d4deeb", "#70d5e9", "#e7bd70", "#79d7a3", "#c4a7e7"),
    }
    assert set(expected) == set(theme.theme_names())
    for name, (bg, fg, workspaces, board, timeline, flow) in expected.items():
        chosen = theme.resolve(name)
        assert chosen is not None
        assert chosen.background == bg
        assert chosen.foreground == fg
        assert chosen.palette["area_workspaces"] == workspaces
        assert chosen.palette["area_board"] == board
        assert chosen.palette["area_timeline"] == timeline
        assert chosen.palette["area_flow"] == flow


def test_theme_help_lists_all_theme_names() -> None:
    help_text = render.plain_text(render.help_lines())
    assert ":theme / :themes" in help_text
    assert "open the theme selector" in help_text
    for name in theme.theme_names():
        assert name in help_text


def test_color_index_maps_to_xterm_256_cube_and_grayscale() -> None:
    assert theme.color_index("#000000") == 16
    assert theme.color_index("#ffffff") == 231
    assert theme.color_index("#ff0000") == 196
    assert 0 <= theme.color_index("#8a8f98") < 256
    assert theme.color_index("zzzzzz") == theme.color_index("#808080")
    assert theme.color_index("#fff") == theme.color_index("#ffffff")


def test_app_attrs_are_attribute_only_when_color_is_disabled(monkeypatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    attrs = app._init_attrs("linear")
    assert attrs["selected"] == curses.A_REVERSE | curses.A_BOLD
    assert attrs["selected_strong"] == curses.A_REVERSE | curses.A_BOLD
    assert attrs["green"] == 0
    assert attrs["area_workspaces"] == curses.A_BOLD
    assert attrs["tab_active"] & curses.A_UNDERLINE


def test_app_attrs_apply_theme_background_and_foreground(monkeypatch) -> None:
    pairs: dict[int, tuple[int, int]] = {}
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(curses, "has_colors", lambda: True)
    monkeypatch.setattr(curses, "start_color", lambda: None)
    monkeypatch.setattr(curses, "use_default_colors", lambda: None)
    monkeypatch.setattr(curses, "COLORS", 256, raising=False)
    monkeypatch.setattr(
        curses,
        "init_pair",
        lambda index, foreground, background: pairs.__setitem__(
            index, (foreground, background)
        ),
    )
    monkeypatch.setattr(curses, "color_pair", lambda index: index)

    attrs = app._init_attrs("github_light")
    background = theme.color_index("#ffffff")
    foreground = theme.color_index("#1f2328")
    token_backgrounds = [
        pairs[theme.TOKENS.index(token) + 1][1]
        for token in theme.TOKENS
        if token not in theme.PILL_TOKENS
    ]
    assert token_backgrounds
    assert set(token_backgrounds) == {background}
    base_index = len(theme.TOKENS) + 1
    assert pairs[base_index] == (foreground, background)
    assert attrs["plain"] == base_index
    assert attrs["bold"] == base_index | curses.A_BOLD
    selection_index = len(theme.TOKENS) + 2
    chosen = theme.resolve("github_light")
    assert pairs[selection_index] == (
        theme.color_index(chosen.palette["accent"]),
        theme.color_index(chosen.selection),
    )
    assert attrs["selected"] == selection_index | curses.A_BOLD
    assert pairs[selection_index + 1] == (foreground, theme.color_index(chosen.selection))
    assert attrs["selected_strong"] == selection_index + 1 | curses.A_BOLD
    pill_index = theme.TOKENS.index("pill_green") + 1
    pill_fg, pill_bg = pairs[pill_index]
    assert pill_fg == background
    assert pill_bg == theme.color_index(theme.resolve("github_light").palette["pill_green"])
