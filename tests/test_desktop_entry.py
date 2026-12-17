from __future__ import annotations

from pathlib import Path

from conftest import Runner
from sek import desktop
from test_task_definition_checks import build_workspace


def test_bare_sek_opens_desktop_when_available(cli: Runner, monkeypatch) -> None:
    calls: list[Path] = []

    def launch(project: Path) -> int:
        calls.append(project)
        return 0

    monkeypatch.setattr(desktop, "can_open", lambda: True)
    monkeypatch.setattr(desktop, "launch", launch)

    assert cli.run() == 0
    assert calls == [cli.project]


def test_bare_sek_without_desktop_prints_hint_and_status(
    cli: Runner, monkeypatch, capsys
) -> None:
    build_workspace(cli.project)
    monkeypatch.setattr(desktop, "can_open", lambda: False)
    monkeypatch.setattr(desktop, "available", lambda: False)

    assert cli.run() == 0
    captured = capsys.readouterr()
    assert "Re-run the sek installer (install.sh)" in captured.err
    assert "PySide6-Essentials" in captured.err
    assert "login: done REQ-001" in captured.out


def test_bare_sek_without_display_prints_hint(cli: Runner, monkeypatch, capsys) -> None:
    monkeypatch.setattr(desktop, "can_open", lambda: False)
    monkeypatch.setattr(desktop, "available", lambda: True)

    assert cli.run() == 0
    captured = capsys.readouterr()
    assert "No graphical display is available" in captured.err
    assert "No planning workspaces" in captured.out


def test_dashboard_without_desktop_exits_one(cli: Runner, monkeypatch, capsys) -> None:
    monkeypatch.setattr(desktop, "can_open", lambda: False)
    monkeypatch.setattr(desktop, "available", lambda: False)

    assert cli.run("dashboard") == 1
    captured = capsys.readouterr()
    assert "Re-run the sek installer (install.sh)" in captured.err
    assert "PySide6-Essentials" in captured.err
    assert "Traceback" not in captured.err


def test_dashboard_opens_desktop(cli: Runner, monkeypatch) -> None:
    calls: list[Path] = []

    def launch(project: Path) -> int:
        calls.append(project)
        return 0

    monkeypatch.setattr(desktop, "can_open", lambda: True)
    monkeypatch.setattr(desktop, "launch", launch)

    assert cli.run("dashboard") == 0
    assert calls == [cli.project]
