"""PySide6 desktop window for planning status.

This module is the only place that imports PySide6.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .. import status
from . import render

REFRESH_INTERVAL_MS = 5000
Loader = Callable[[Path], dict]
LOGGER = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, project: Path, loader: Loader | None = None) -> None:
        super().__init__()
        self.project = Path(project)
        self._loader = loader or status.collect
        self._selected_slug: str | None = None
        self._workspaces: list[dict] = []

        self.setWindowTitle(f"sek status — {self.project}")
        self.resize(1000, 680)

        self.refresh_button = QPushButton("Refresh")
        self.workspace_list = QListWidget()
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(True)
        self.detail.setReadOnly(True)

        top = QHBoxLayout()
        top.addWidget(self.refresh_button)
        top.addStretch(1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.workspace_list)
        splitter.addWidget(self.detail)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(splitter)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self.timer = QTimer(self)
        self.timer.setInterval(REFRESH_INTERVAL_MS)
        self.refresh_button.clicked.connect(self.reload)
        self.workspace_list.currentRowChanged.connect(self._on_row_changed)
        self.timer.timeout.connect(self.reload)

        self.reload()
        self.timer.start()

    def reload(self) -> None:
        try:
            data = self._loader(self.project)
        except Exception as exc:  # boundary: keep the window open and show the error
            LOGGER.exception("failed to load workspace status for %s", self.project)
            self._show_error(str(exc) or exc.__class__.__name__)
            return
        self._apply(data)

    def _apply(self, data: dict) -> None:
        workspaces = data.get("workspaces") if isinstance(data, dict) else None
        if not isinstance(workspaces, list):
            self._show_error("invalid status data: expected a workspaces list")
            return

        cleaned = [
            item
            for item in workspaces
            if isinstance(item, dict)
            and isinstance(item.get("slug"), str)
            and item["slug"]
        ]
        self._workspaces = cleaned
        previous = self._selected_slug

        self.workspace_list.blockSignals(True)
        self.workspace_list.clear()
        for workspace in cleaned:
            item = QListWidgetItem(render.workspace_label(workspace))
            item.setData(Qt.ItemDataRole.UserRole, workspace["slug"])
            self.workspace_list.addItem(item)
        self.workspace_list.blockSignals(False)

        slugs = [workspace["slug"] for workspace in cleaned]
        if not slugs:
            self._selected_slug = None
            self.detail.setHtml(render.render_empty(self.project))
            return
        row = slugs.index(previous) if previous in slugs else 0
        self.workspace_list.setCurrentRow(row)

    def _on_row_changed(self, row: int) -> None:
        if row < 0:
            self._selected_slug = None
            self.detail.setHtml(render.render_empty(self.project))
            return
        item = self.workspace_list.item(row)
        slug = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        self._selected_slug = slug if isinstance(slug, str) else None
        workspace = next(
            (item for item in self._workspaces if item.get("slug") == self._selected_slug),
            None,
        )
        if workspace is None:
            self.detail.setHtml(render.render_empty(self.project))
            return
        self.detail.setHtml(render.render_workspace(workspace))

    def _show_error(self, message: str) -> None:
        self.detail.setHtml(render.render_error(message, project=self.project))


def run(project: Path) -> int:
    app = QApplication.instance()
    if app is None:
        app = QApplication([sys.argv[0]] if sys.argv else ["sek"])
    window = MainWindow(project)
    window.show()
    return app.exec()
