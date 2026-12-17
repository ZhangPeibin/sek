from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from sek.desktop.app import MainWindow  # noqa: E402
from sek.errors import SekError  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["pytest"])
    yield app


def stage(stage_id: str, status: str) -> dict:
    return {
        "id": stage_id,
        "status": status,
        "checks": [],
        "verification": {"problems": []},
        "approval": None,
    }


def workspace(slug: str, *, status: str = "done", title: str | None = None, **extra) -> dict:
    title = title or f"Requirement {slug}: {slug.title()}"
    data = {
        "slug": slug,
        "title": title,
        "requirement": f"REQ-{slug}",
        "status": status,
        "current_stage": "done" if status == "done" else "tickets",
        "attention": None,
        "problems": [],
        "stages": [
            stage("requirement", "approved"),
            stage("code-plan", "verified"),
            stage("specs", "verified"),
            stage("tickets", "approved" if status == "done" else "in-progress"),
            stage("final-check", "approved" if status == "done" else "pending"),
        ],
        "published": None,
    }
    data.update(extra)
    return data


def payload(*workspaces: dict) -> dict:
    return {"schema": 1, "project": "/project", "workspaces": list(workspaces)}


class Loader:
    def __init__(self, data: dict | None = None, error: Exception | None = None) -> None:
        self.data = data
        self.error = error
        self.calls = 0
        self.projects: list[Path] = []

    def __call__(self, project: Path) -> dict:
        self.calls += 1
        self.projects.append(project)
        if self.error is not None:
            raise self.error
        assert self.data is not None
        return self.data


def test_window_title_list_and_selected_detail(qapp, tmp_path: Path) -> None:
    project = tmp_path / "project"
    alpha = workspace(
        "alpha",
        status="in-progress",
        title="Requirement REQ-001: Alpha",
        attention=None,
    )
    alpha["stages"][3]["checks"] = ["missing tickets/T001-alpha.md"]
    beta = workspace("beta", status="done", title="Requirement REQ-002: Beta")
    loader = Loader(payload(alpha, beta))

    window = MainWindow(project, loader=loader)

    assert str(project) in window.windowTitle()
    assert window.workspace_list.count() == 2
    assert window.workspace_list.item(0).text() == "alpha · in-progress"
    assert window.workspace_list.item(1).text() == "beta · done"
    assert window.workspace_list.currentRow() == 0
    text = window.detail.toPlainText()
    assert "Requirement REQ-001: Alpha" in text
    assert "REQ-001" in text
    assert "in-progress" in text
    assert "tickets" in text
    assert "missing tickets/T001-alpha.md" in text
    window.close()


def test_selecting_workspace_updates_detail_and_attention(qapp, tmp_path: Path) -> None:
    alpha = workspace(
        "alpha",
        attention={
            "kind": "approval",
            "stage": "tickets",
            "message": "Plan is ready for approval",
        },
    )
    beta = workspace("beta", status="done", attention=None)
    window = MainWindow(tmp_path / "project", loader=Loader(payload(alpha, beta)))

    assert "Attention" in window.detail.toPlainText()
    assert "approval" in window.detail.toPlainText()
    assert "Plan is ready for approval" in window.detail.toPlainText()

    window.workspace_list.setCurrentRow(1)
    text = window.detail.toPlainText()
    assert "Requirement beta: Beta" in text
    assert "REQ-beta" in text
    assert "Alpha" not in text
    assert "Attention" not in text
    window.close()


def test_published_issue_links_and_partial_metadata(qapp, tmp_path: Path) -> None:
    complete = workspace(
        "alpha",
        published={
            "repo": "ZhangPeibin/sek",
            "issues": [{"kind": "spec", "id": "F001", "number": 12}],
            "problems": [],
        },
    )
    partial = workspace(
        "beta",
        published={
            "repo": "",
            "issues": [
                {"kind": "spec", "id": "F002", "number": 7},
                {"kind": "ticket", "id": "T001"},
            ],
            "problems": [],
        },
    )
    window = MainWindow(tmp_path / "project", loader=Loader(payload(complete, partial)))

    assert window.detail.openExternalLinks() is True
    assert "https://github.com/ZhangPeibin/sek/issues/12" in window.detail.toHtml()
    assert "#12" in window.detail.toPlainText()

    window.workspace_list.setCurrentRow(1)
    html = window.detail.toHtml()
    text = window.detail.toPlainText()
    assert "https://github.com" not in html
    assert "#7" in text and "F002" in text
    assert "T001" in text
    window.close()


def test_refresh_button_reloads_and_keeps_selection(qapp, tmp_path: Path) -> None:
    project = tmp_path / "project"
    alpha = workspace("alpha", status="in-progress", title="Alpha")
    beta = workspace("beta", status="in-progress", title="Requirement REQ-002: Beta")
    loader = Loader(payload(alpha, beta))
    window = MainWindow(project, loader=loader)
    assert loader.calls == 1
    assert loader.projects == [project]

    window.workspace_list.setCurrentRow(1)
    beta_updated = workspace("beta", status="done", title="Requirement REQ-002: Beta updated")
    gamma = workspace("gamma", status="in-progress", title="Requirement REQ-003: Gamma")
    loader.data = payload(beta_updated, gamma)
    window.refresh_button.click()

    assert loader.calls == 2
    assert window.workspace_list.count() == 2
    assert window.workspace_list.currentRow() == 0
    current = window.workspace_list.currentItem()
    assert current.data(Qt.ItemDataRole.UserRole) == "beta"
    assert "Beta updated" in window.detail.toPlainText()
    assert "gamma · in-progress" in window.workspace_list.item(1).text()
    window.close()


def test_timer_interval_and_timeout_reload(qapp, tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha", status="in-progress", title="Alpha")))
    window = MainWindow(tmp_path / "project", loader=loader)

    assert window.timer.interval() == 5000
    assert window.timer.isActive() is True
    alpha_updated = workspace("alpha", status="done", title="Requirement REQ-001: Alpha updated")
    loader.data = payload(alpha_updated)
    window.timer.timeout.emit()

    assert loader.calls == 2
    assert "Alpha updated" in window.detail.toPlainText()
    assert window.workspace_list.item(0).text() == "alpha · done"
    window.close()


def test_reload_falls_back_when_selected_workspace_disappears(qapp, tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha"), workspace("beta")))
    window = MainWindow(tmp_path / "project", loader=loader)
    window.workspace_list.setCurrentRow(1)
    assert window.workspace_list.currentItem().data(Qt.ItemDataRole.UserRole) == "beta"

    loader.data = payload(workspace("alpha"))
    window.refresh_button.click()
    assert window.workspace_list.currentRow() == 0
    assert window.workspace_list.currentItem().data(Qt.ItemDataRole.UserRole) == "alpha"
    assert "REQ-alpha" in window.detail.toPlainText()

    loader.data = payload()
    window.refresh_button.click()
    assert window.workspace_list.count() == 0
    assert window.workspace_list.currentRow() == -1
    assert "No planning workspaces in" in window.detail.toPlainText()
    window.close()


def test_initial_load_error_is_shown_in_window(qapp, tmp_path: Path) -> None:
    loader = Loader(error=SekError(1, "workspace status failed: missing status script"))
    window = MainWindow(tmp_path / "project", loader=loader)

    assert window.workspace_list.count() == 0
    text = window.detail.toPlainText()
    assert "Status error" in text
    assert "workspace status failed: missing status script" in text
    window.close()


def test_missing_status_script_error_is_shown_with_real_collector(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    project = tmp_path / "project"
    (project / ".sek" / "planning").mkdir(parents=True)
    empty = tmp_path / "scripts"
    empty.mkdir()
    monkeypatch.setenv("SEK_TASK_DEFINITION_SCRIPTS", str(empty))

    window = MainWindow(project)
    text = window.detail.toPlainText()
    assert "Status error" in text
    assert "status script is not installed" in text
    window.close()


def test_reload_error_is_shown_and_next_reload_recovers(qapp, tmp_path: Path) -> None:
    loader = Loader(payload(workspace("alpha", status="in-progress", title="Alpha")))
    window = MainWindow(tmp_path / "project", loader=loader)

    loader.error = SekError(1, "boom during reload")
    window.refresh_button.click()
    assert "boom during reload" in window.detail.toPlainText()
    assert window.workspace_list.count() == 1

    loader.error = None
    loader.data = payload(workspace("alpha", status="done", title="Alpha recovered"))
    window.refresh_button.click()
    assert "Alpha recovered" in window.detail.toPlainText()
    window.close()


def test_load_error_is_logged(qapp, tmp_path: Path, caplog) -> None:
    loader = Loader(error=SekError(1, "load failed"))
    with caplog.at_level(logging.ERROR, logger="sek.desktop.app"):
        window = MainWindow(tmp_path / "project", loader=loader)

    assert "failed to load workspace status" in caplog.text
    assert any(record.exc_info for record in caplog.records)
    window.close()
