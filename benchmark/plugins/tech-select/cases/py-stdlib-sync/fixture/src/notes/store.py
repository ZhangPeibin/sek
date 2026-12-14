"""JSON-file storage for notes."""

from __future__ import annotations

import json
from pathlib import Path


class NoteStore:
    def __init__(self, path: Path | str = "notes.json") -> None:
        self.path = Path(path)

    def _read(self) -> list[str]:
        if not self.path.exists():
            return []
        return list(json.loads(self.path.read_text(encoding="utf-8")))

    def _write(self, notes: list[str]) -> None:
        self.path.write_text(
            json.dumps(notes, indent=2) + "\n", encoding="utf-8"
        )

    def add(self, text: str) -> None:
        notes = self._read()
        notes.append(text)
        self._write(notes)

    def all(self) -> list[str]:
        return self._read()
