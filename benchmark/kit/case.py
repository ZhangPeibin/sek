"""One benchmark case, loaded from its directory."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    fixture: Path
    model: str | None
    max_turns: int
    budget_seconds: int = 1800


def load_case(case_dir: Path, max_turns: int | None = None) -> Case:
    data = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    return Case(
        id=data["id"],
        prompt=(case_dir / data["prompt"]).read_text(encoding="utf-8").strip(),
        fixture=case_dir / data.get("fixture", "fixture"),
        model=data.get("model"),
        max_turns=max_turns or int(data.get("max_turns", 120)),
        budget_seconds=int(data.get("budget_seconds", 1800)),
    )
