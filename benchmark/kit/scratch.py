"""A throwaway HOME for one headless run.

The scratch home copies only the provider auth and config. It never copies the
user's skill directories or global AGENTS.md, so the workspace skill is the only
skill source.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Scratch:
    home: Path
    env: dict[str, str]


def _copy_auth(data: Path) -> None:
    source = Path.home() / ".local/share/opencode/auth.json"
    if source.is_file():
        shutil.copy2(source, data / "auth.json")


def _copy_state(state: Path) -> None:
    source = Path.home() / ".local/state/opencode"
    for name in ("model.json", "kv.json"):
        path = source / name
        if path.is_file():
            shutil.copy2(path, state / name)


def _copy_config(config: Path) -> None:
    source = Path.home() / ".config/opencode"
    for name in ("opencode.json", "opencode.jsonc"):
        path = source / name
        if not path.is_file():
            continue
        if name.endswith(".json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            data.pop("skills", None)
            (config / name).write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf-8"
            )
        else:
            text = path.read_text(encoding="utf-8")
            text = re.sub(
                r'"skills"\s*:\s*\{.*?\}\s*,?', "", text, flags=re.DOTALL
            )
            (config / name).write_text(text, encoding="utf-8")


def create() -> Scratch:
    home = Path(tempfile.mkdtemp(prefix="sek-bench-home-"))
    config = home / ".config" / "opencode"
    data = home / ".local" / "share" / "opencode"
    state = home / ".local" / "state" / "opencode"
    for path in (config, data, state, home / ".cache", home / "tmp"):
        path.mkdir(parents=True, exist_ok=True)

    _copy_auth(data)
    _copy_state(state)
    _copy_config(config)

    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "XDG_STATE_HOME": str(home / ".local" / "state"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "TMPDIR": str(home / "tmp"),
        "TERM": os.environ.get("TERM", "dumb"),
        "SHELL": os.environ.get("SHELL", "/bin/sh"),
    }
    for key in ("LANG", "LC_ALL", "LC_CTYPE"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    for key, value in os.environ.items():
        if key.startswith(
            ("OPENCODE_", "ANTHROPIC_", "OPENAI_", "GOOGLE_", "AZURE_", "AWS_")
        ):
            env[key] = value
    return Scratch(home, env)
