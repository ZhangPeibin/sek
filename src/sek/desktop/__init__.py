"""Optional desktop interface for sek.

Importing this module must not require PySide6. The GUI dependency lives behind
``desktop`` in the package extras and is imported only when the interface opens.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

from ..errors import SekError

EXTRA = "PySide6-Essentials"


def available() -> bool:
    return importlib.util.find_spec("PySide6") is not None


def graphical() -> bool:
    return sys.platform == "darwin" or bool(
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    )


def can_open() -> bool:
    return available() and graphical()


def install_hint() -> str:
    if not available():
        return (
            "The sek desktop interface is not installed. "
            "Re-run the sek installer (install.sh) to add it, or install "
            f"{EXTRA} into the sek tool environment."
        )
    return "No graphical display is available, so the sek desktop interface cannot open."


def launch(project: Path) -> int:
    try:
        from .app import run
    except ImportError as exc:
        raise SekError(1, "the sek desktop interface is not available in this build") from exc
    return run(project)
