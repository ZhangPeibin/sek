"""One benchmark case, loaded from its directory."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    fixture: Path | None
    model: str | None
    max_turns: int
    budget_seconds: int = 1800
    runs: int = 1
    arm: str = "on"
    load: str = "auto"
    adapter: str | None = None
    repo: dict[str, str] | None = None


def load_case(case_dir: Path, max_turns: int | None = None) -> Case:
    data = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    fixture_path = case_dir / data.get("fixture", "fixture")
    fixture = fixture_path if fixture_path.is_dir() else None
    adapter = data.get("adapter")
    if adapter is not None and adapter not in ("tui", "headless"):
        raise ValueError(f"{case_dir}/case.json: adapter must be tui or headless")
    load = data.get("load", "auto")
    if load not in ("auto", "force"):
        raise ValueError(f"{case_dir}/case.json: load must be auto or force")
    arm = data.get("arm", "on")
    if arm not in ("on", "off"):
        raise ValueError(f"{case_dir}/case.json: arm must be on or off")
    return Case(
        id=data["id"],
        prompt=(case_dir / data["prompt"]).read_text(encoding="utf-8").strip(),
        fixture=fixture,
        model=data.get("model"),
        max_turns=max_turns or int(data.get("max_turns", 120)),
        budget_seconds=int(data.get("budget_seconds", 1800)),
        runs=int(data.get("runs", 1)),
        arm=arm,
        load=load,
        adapter=adapter,
        repo=data.get("repo"),
    )
