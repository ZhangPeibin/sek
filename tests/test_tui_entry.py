from __future__ import annotations

import sys
from pathlib import Path

from conftest import Runner
from test_task_definition_checks import build_workspace


def test_bare_sek_opens_tui_when_interactive(cli: Runner, monkeypatch) -> None:
    calls: list[Path] = []

    def launch(project: Path) -> int:
        calls.append(project)
        return 0

    monkeypatch.setattr("sek.tui.interactive", lambda: True)
    monkeypatch.setattr("sek.tui.launch", launch)

    assert cli.run() == 0
    assert calls == [cli.project]


def test_dashboard_opens_tui_when_interactive(cli: Runner, monkeypatch) -> None:
    calls: list[Path] = []

    def launch(project: Path) -> int:
        calls.append(project)
        return 0

    monkeypatch.setattr("sek.tui.interactive", lambda: True)
    monkeypatch.setattr("sek.tui.launch", launch)

    assert cli.run("dashboard") == 0
    assert calls == [cli.project]


def test_bare_sek_without_tty_prints_status_text(cli: Runner, monkeypatch, capsys) -> None:
    build_workspace(cli.project)
    called: list[Path] = []
    monkeypatch.setattr("sek.tui.interactive", lambda: False)
    monkeypatch.setattr("sek.tui.launch", lambda project: called.append(project) or 0)

    assert cli.run() == 0
    captured = capsys.readouterr()
    assert called == []
    assert "login: done REQ-001" in captured.out
    assert "Summary: workspaces=1" in captured.out


def test_dashboard_without_tty_exits_one(cli: Runner, monkeypatch, capsys) -> None:
    called: list[Path] = []
    monkeypatch.setattr("sek.tui.interactive", lambda: False)
    monkeypatch.setattr("sek.tui.launch", lambda project: called.append(project) or 0)

    assert cli.run("dashboard") == 1
    captured = capsys.readouterr()
    assert called == []
    assert "needs an interactive terminal" in captured.err
    assert "Traceback" not in captured.err


def test_tui_interactive_checks_both_streams(monkeypatch) -> None:
    from sek import tui

    class Stream:
        def __init__(self, tty: bool) -> None:
            self.tty = tty

        def isatty(self) -> bool:
            return self.tty

    monkeypatch.setattr(sys, "stdin", Stream(True))
    monkeypatch.setattr(sys, "stdout", Stream(True))
    assert tui.interactive() is True

    monkeypatch.setattr(sys, "stdout", Stream(False))
    assert tui.interactive() is False

    monkeypatch.setattr(sys, "stdin", Stream(False))
    monkeypatch.setattr(sys, "stdout", Stream(True))
    assert tui.interactive() is False
