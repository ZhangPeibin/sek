from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .errors import SekError


@dataclass(frozen=True)
class Catalog:
    team: tuple[str, ...]
    tech: dict[str, tuple[str, ...]]


def load(cache: Path) -> Catalog:
    root = cache / "rules"
    team_dir = root / "team"
    tech_dir = root / "tech"
    if not team_dir.is_dir() or not tech_dir.is_dir():
        raise SekError(2, "rules cache is incomplete. Run `sek update` again.")
    team = tuple(
        sorted(path.relative_to(root).as_posix() for path in team_dir.rglob("*.md"))
    )
    tech: dict[str, tuple[str, ...]] = {}
    for stack_dir in sorted(tech_dir.iterdir()):
        if not stack_dir.is_dir():
            continue
        files = tuple(
            sorted(path.relative_to(root).as_posix() for path in stack_dir.rglob("*.md"))
        )
        if files:
            tech[stack_dir.name] = files
    return Catalog(team=team, tech=tech)


def validate_stacks(catalog: Catalog, stacks: list[str]) -> None:
    unknown = [stack for stack in stacks if stack not in catalog.tech]
    if unknown:
        raise SekError(1, f"unknown stack {unknown[0]}: expected one of {sorted(catalog.tech)}")


def select(catalog: Catalog, stacks: list[str], team_only: bool) -> tuple[list[str], list[str]]:
    if team_only:
        return list(catalog.team), []
    # Keep the user's first-seen order and a single reference per rule.
    chosen = list(dict.fromkeys(stacks))
    validate_stacks(catalog, chosen)
    selected = list(catalog.team)
    for stack in chosen:
        selected.extend(catalog.tech[stack])
    return selected, chosen
