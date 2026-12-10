from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import SekError

DEFAULT_RULES_REPO = "https://github.com/ZhangPeibin/sek.git"
DEFAULT_RULES_REF = "main"
ALLOWED_KEYS = {"rules_repo", "rules_ref"}


@dataclass(frozen=True)
class Config:
    rules_repo: str
    rules_ref: str


@dataclass(frozen=True)
class Paths:
    sek_dir: Path
    config: Path
    cache: Path
    metadata: Path
    skills_state: Path


def paths() -> Paths:
    home = Path.home()
    sek_dir = home / ".sek"
    return Paths(
        sek_dir=sek_dir,
        config=sek_dir / "config.toml",
        cache=sek_dir / "cache",
        metadata=sek_dir / "metadata.json",
        skills_state=sek_dir / "skills.json",
    )


def load(create: bool = False) -> Config:
    place = paths()
    if not place.config.exists():
        if not create:
            return Config(DEFAULT_RULES_REPO, DEFAULT_RULES_REF)
        place.sek_dir.mkdir(parents=True, exist_ok=True)
        place.config.write_text(
            f'rules_repo = "{DEFAULT_RULES_REPO}"\nrules_ref = "{DEFAULT_RULES_REF}"\n',
            encoding="utf-8",
        )
    try:
        data = tomllib.loads(place.config.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise SekError(1, f"invalid config {place.config}: {exc}") from exc
    unknown = sorted(set(data) - ALLOWED_KEYS)
    if unknown:
        raise SekError(1, f"invalid config key {unknown[0]}: expected rules_repo or rules_ref")
    repo = os.environ.get("SEK_RULES_REPO", data.get("rules_repo", DEFAULT_RULES_REPO))
    ref = os.environ.get("SEK_RULES_REF", data.get("rules_ref", DEFAULT_RULES_REF))
    if not isinstance(repo, str) or not repo.strip():
        raise SekError(1, "invalid config rules_repo: expected a non-empty string")
    if not isinstance(ref, str) or not ref.strip():
        raise SekError(1, "invalid config rules_ref: expected a non-empty string")
    return Config(repo.strip(), ref.strip())
