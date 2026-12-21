from __future__ import annotations

from pathlib import Path

import pytest

from sek import config
from sek.errors import SekError
from sek.tui import theme


def _isolate_home(tmp_path: Path, monkeypatch) -> Path:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SEK_RULES_REPO", raising=False)
    monkeypatch.delenv("SEK_RULES_REF", raising=False)
    return home


def test_config_load_accepts_optional_theme_and_rejects_unknown(tmp_path: Path, monkeypatch) -> None:
    home = _isolate_home(tmp_path, monkeypatch)
    directory = home / ".sek"
    directory.mkdir(parents=True)
    config_file = directory / "config.toml"
    config_file.write_text(
        'rules_repo = "https://example.com/rules.git"\n'
        'rules_ref = "main"\n'
        'theme = "dracula"\n',
        encoding="utf-8",
    )
    settings = config.load()
    assert settings.rules_repo == "https://example.com/rules.git"
    assert settings.rules_ref == "main"
    assert settings.theme == "dracula"

    config_file.write_text(
        'rules_repo = "https://example.com/rules.git"\nrules_ref = "main"\n',
        encoding="utf-8",
    )
    assert config.load().theme is None

    config_file.write_text('rules_repo = "https://example.com/rules.git"\ntheme = 123\n', encoding="utf-8")
    assert config.load().theme is None

    config_file.write_text('nope = "x"\n', encoding="utf-8")
    with pytest.raises(SekError):
        config.load()


def test_save_theme_preserves_other_entries_and_replaces_theme(tmp_path: Path, monkeypatch) -> None:
    home = _isolate_home(tmp_path, monkeypatch)
    directory = home / ".sek"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_text(
        'rules_repo = "https://example.com/rules.git"\nrules_ref = "v1"\n',
        encoding="utf-8",
    )
    config.save_theme("dracula")
    settings = config.load()
    assert settings.rules_repo == "https://example.com/rules.git"
    assert settings.rules_ref == "v1"
    assert settings.theme == "dracula"

    config.save_theme("nord")
    settings = config.load()
    assert settings.rules_repo == "https://example.com/rules.git"
    assert settings.rules_ref == "v1"
    assert settings.theme == "nord"
    text = (directory / "config.toml").read_text(encoding="utf-8")
    assert text.count("theme =") == 1


def test_save_theme_creates_config_when_missing(tmp_path: Path, monkeypatch) -> None:
    home = _isolate_home(tmp_path, monkeypatch)
    config.save_theme("github_dark")
    assert (home / ".sek" / "config.toml").exists()
    settings = config.load()
    assert settings.theme == "github_dark"
    assert settings.rules_repo == config.DEFAULT_RULES_REPO
    assert settings.rules_ref == config.DEFAULT_RULES_REF


def test_save_theme_rejects_malformed_existing_config(tmp_path: Path, monkeypatch) -> None:
    home = _isolate_home(tmp_path, monkeypatch)
    directory = home / ".sek"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_text("rules_repo = [", encoding="utf-8")
    with pytest.raises(SekError):
        config.save_theme("nord")


def test_startup_theme_uses_config_and_environment_precedence(tmp_path: Path, monkeypatch) -> None:
    home = _isolate_home(tmp_path, monkeypatch)
    directory = home / ".sek"
    directory.mkdir(parents=True)
    config_file = directory / "config.toml"
    config_file.write_text('theme = "dracula"\n', encoding="utf-8")

    assert theme.startup_theme({}) == "dracula"
    assert theme.startup_theme({"SEK_TUI_THEME": "nord"}) == "nord"
    assert theme.startup_theme({"SEK_TUI_THEME": "nope"}) == theme.DEFAULT_THEME

    config_file.write_text('theme = "removed_theme"\n', encoding="utf-8")
    assert theme.startup_theme({}) == theme.DEFAULT_THEME

    config_file.write_text("rules_repo = [", encoding="utf-8")
    assert theme.startup_theme({}) == theme.DEFAULT_THEME
