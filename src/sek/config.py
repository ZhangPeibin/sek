from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .errors import SekError

DEFAULT_RULES_REPO = "https://github.com/ZhangPeibin/sek.git"
DEFAULT_RULES_REF = "main"
ALLOWED_KEYS = {"rules_repo", "rules_ref", "theme"}


@dataclass(frozen=True)
class Config:
    rules_repo: str
    rules_ref: str
    theme: str | None = None
    release: str | None = None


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


def pinned_release(place: Paths) -> str | None:
    pin = place.sek_dir / "release"
    try:
        release = pin.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise SekError(1, f"cannot read release pin {pin}") from exc
    if release != f"v{__version__}":
        raise SekError(1, f"release pin conflicts with CLI v{__version__}. Rerun the installer.")
    return release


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
        raise SekError(
            1,
            f"invalid config key {unknown[0]}: expected rules_repo, rules_ref, or theme",
        )
    repo = os.environ.get("SEK_RULES_REPO", data.get("rules_repo", DEFAULT_RULES_REPO))
    ref = os.environ.get("SEK_RULES_REF", data.get("rules_ref", DEFAULT_RULES_REF))
    if not isinstance(repo, str) or not repo.strip():
        raise SekError(1, "invalid config rules_repo: expected a non-empty string")
    if not isinstance(ref, str) or not ref.strip():
        raise SekError(1, "invalid config rules_ref: expected a non-empty string")
    raw_theme = data.get("theme")
    saved_theme = (
        raw_theme.strip()
        if isinstance(raw_theme, str) and raw_theme.strip()
        else None
    )
    release = pinned_release(place)
    return Config(repo.strip(), release or ref.strip(), saved_theme, release)


def _toml_string(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def save_theme(theme_name: str, place: Paths | None = None) -> None:
    place = place or paths()
    data: dict[str, object] = {}
    if place.config.exists():
        try:
            data = tomllib.loads(place.config.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            raise SekError(1, f"invalid config {place.config}: {exc}") from exc
    data["theme"] = theme_name
    lines: list[str] = []
    for key, value in data.items():
        if isinstance(value, str):
            lines.append(f"{key} = {_toml_string(value)}")
        elif isinstance(value, bool):
            lines.append(f"{key} = {'true' if value else 'false'}")
        elif isinstance(value, (int, float)):
            lines.append(f"{key} = {value}")
        else:
            raise SekError(1, f"invalid config value for {key}")
    place.sek_dir.mkdir(parents=True, exist_ok=True)
    place.config.write_text("\n".join(lines) + "\n", encoding="utf-8")
