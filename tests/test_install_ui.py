"""User-facing installation feedback at the CLI entry point."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from threading import Event

import pytest

from conftest import Runner
from sek import cache


class Terminal(io.StringIO):
    encoding = "utf-8"

    def isatty(self) -> bool:
        return True


def terminal(monkeypatch):
    out, err = Terminal(), Terminal()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setenv("COLUMNS", "80")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("CI", raising=False)
    return out, err


@pytest.mark.parametrize(("command", "summary"), [
    (["setup", "--stack", "go"], "1 skill  ·  8 rules"),
    (["skills", "install"], "1 skill"),
    (["skills", "reinstall"], "1 skill"),
    (["rules", "install", "--team-only"], "5 rules"),
])
def test_install_shows_actual_counts_once(cli: Runner, remote: Path, monkeypatch, command, summary):
    out, err = terminal(monkeypatch)
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run(*command) == 0
    assert out.getvalue().count("Commit: ") == 1
    assert "\x1b" not in out.getvalue()
    screen = err.getvalue()
    assert screen.count("Shared Engineering Knowledge") == 1
    assert "/\\_/\\" in screen
    assert "( ^.^ )" in screen and summary in screen
    assert "\x1b[" in screen


@pytest.mark.parametrize(("key", "value"), [
    ("TERM", "dumb"), ("CI", "1"), ("NO_COLOR", "1"), ("COLUMNS", "38"),
])
def test_install_plain_mode(cli: Runner, remote: Path, monkeypatch, key, value):
    out, err = terminal(monkeypatch)
    monkeypatch.setenv(key, value)
    cli.config(remote)
    assert cli.run("update") == cli.run("setup") == 0
    assert "Skills:" in out.getvalue() and "Imported:" in out.getvalue()
    assert err.getvalue() == ""


def test_preview_never_claims_to_have_installed_rules(cli: Runner, remote: Path, monkeypatch):
    out, err = terminal(monkeypatch)
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run("rules", "install", "--dry-run") == 0
    assert "Previewing rules" in err.getvalue()
    assert "Add .sek/manifest.json" in out.getvalue()
    assert "Installed" not in err.getvalue()
    assert not (cli.project / ".sek").exists()


def test_failed_setup_keeps_partial_result_and_error(cli: Runner, remote: Path, monkeypatch):
    out, err = terminal(monkeypatch)
    cli.config(remote)
    assert cli.run("update") == 0
    assert cli.run("setup", "--stack", "missing") != 0
    assert "Skills:" in out.getvalue() and "Imported:" not in out.getvalue()
    assert "Error:" in err.getvalue() and "missing" in err.getvalue()
    assert "Shared Engineering Knowledge" not in err.getvalue()


def test_piped_install_preserves_plain_output(cli: Runner, remote: Path, capsys):
    cli.config(remote)
    assert cli.run("update") == cli.run("setup") == 0
    out, err = capsys.readouterr()
    assert "Skills:" in out and "Imported:" in out and "\x1b" not in out
    assert err == ""


def test_progress_moves_during_work_and_clears_on_interrupt(cli: Runner, monkeypatch):
    _, err = terminal(monkeypatch)
    moved = Event()
    initial = []

    def observe(text):
        if "✦" in text:
            if not initial:
                initial.append(text)
            elif text != initial[0]:
                moved.set()
        return io.StringIO.write(err, text)

    def interrupt(*args):
        assert moved.wait(timeout=3)
        raise KeyboardInterrupt

    monkeypatch.setattr(err, "write", observe)
    monkeypatch.setattr(cache, "update", interrupt)
    with pytest.raises(KeyboardInterrupt):
        cli.run("update")
    assert err.getvalue().endswith("\r\x1b[2K")
