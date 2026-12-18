from __future__ import annotations

from sek.tui import theme


def test_default_theme_reads_environment_and_falls_back() -> None:
    assert theme.default_theme({}) == "linear"
    assert theme.default_theme({"SEK_TUI_THEME": "catppuccin_mocha"}) == "catppuccin_mocha"
    assert theme.default_theme({"SEK_TUI_THEME": "unknown"}) == "linear"
    assert theme.default_theme({"SEK_TUI_THEME": "  Linear  "}) == "linear"


def test_resolve_returns_theme_or_none() -> None:
    assert theme.resolve("linear").label == "Linear"
    assert theme.resolve("CATPPUCCIN_MOCHA").name == "catppuccin_mocha"
    assert theme.resolve("nope") is None
    assert theme.resolve(None) is None
    assert set(theme.theme_names()) == {
        "linear",
        "catppuccin_mocha",
        "high_contrast",
        "color_blind",
    }


def test_every_theme_defines_every_token_and_ansi_fallback() -> None:
    for name in theme.theme_names():
        chosen = theme.THEMES[name]
        assert set(chosen.palette) == set(theme.TOKENS)
        for token in theme.TOKENS:
            color = chosen.palette[token]
            assert color.startswith("#") and len(color) == 7
            assert token in theme.ANSI_FALLBACK


def test_color_index_maps_to_xterm_256_cube_and_grayscale() -> None:
    assert theme.color_index("#000000") == 16
    assert theme.color_index("#ffffff") == 231
    assert theme.color_index("#ff0000") == 196
    assert 0 <= theme.color_index("#8a8f98") < 256
    assert theme.color_index("zzzzzz") == theme.color_index("#808080")
    assert theme.color_index("#fff") == theme.color_index("#ffffff")


def test_app_attrs_are_attribute_only_when_color_is_disabled(monkeypatch) -> None:
    import curses

    from sek.tui import app

    monkeypatch.setenv("NO_COLOR", "1")
    attrs = app._init_attrs("linear")
    assert attrs["selected"] == curses.A_REVERSE | curses.A_BOLD
    assert attrs["green"] == 0
    assert attrs["tab_active"] & curses.A_UNDERLINE
