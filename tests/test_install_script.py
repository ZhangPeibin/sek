from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install.sh"
DEFAULT_SPEC = "git+https://github.com/ZhangPeibin/sek"


def run_install(tmp_path: Path, *, extra: dict[str, str] | None = None) -> str:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text("#!/bin/sh\nprintf 'UV:%s\\n' \"$*\"\n", encoding="utf-8")
    uv.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin"
    env.pop("SEK_INSTALL_SPEC", None)
    env.pop("SEK_VERSION", None)
    if extra:
        env.update(extra)
    completed = subprocess.run(
        ["sh", str(SCRIPT)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    return completed.stdout


def test_installs_plain_cli_without_gui_toolkit(tmp_path: Path) -> None:
    output = run_install(tmp_path)
    assert (
        f"UV:tool install --upgrade --force --python 3.12 {DEFAULT_SPEC}"
    ) in output
    assert "PySide6" not in output
    assert "desktop" not in output.lower()


def test_uses_custom_install_spec(tmp_path: Path) -> None:
    output = run_install(tmp_path, extra={"SEK_INSTALL_SPEC": "/local/sek"})
    assert (
        "UV:tool install --upgrade --force --python 3.12 /local/sek"
    ) in output


def test_pins_version_with_sek_version(tmp_path: Path) -> None:
    output = run_install(tmp_path, extra={"SEK_VERSION": "v0.2.0"})
    assert (
        f"UV:tool install --upgrade --force --python 3.12 {DEFAULT_SPEC}@v0.2.0"
    ) in output


def test_explicit_install_spec_wins_over_sek_version(tmp_path: Path) -> None:
    output = run_install(
        tmp_path,
        extra={"SEK_INSTALL_SPEC": "/local/sek", "SEK_VERSION": "v0.2.0"},
    )
    assert (
        "UV:tool install --upgrade --force --python 3.12 /local/sek"
    ) in output
