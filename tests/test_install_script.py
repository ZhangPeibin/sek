from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install.sh"
DEFAULT_SPEC = "git+https://github.com/ZhangPeibin/sek"


def fake_bin(tmp_path: Path, uname: str = "Darwin") -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text("#!/bin/sh\nprintf 'UV:%s\\n' \"$*\"\n", encoding="utf-8")
    uv.chmod(0o755)
    uname_script = bin_dir / "uname"
    uname_script.write_text(f"#!/bin/sh\necho {uname}\n", encoding="utf-8")
    uname_script.chmod(0o755)
    return bin_dir


def run_install(tmp_path: Path, *, uname: str = "Darwin", extra: dict[str, str] | None = None) -> str:
    bin_dir = fake_bin(tmp_path, uname=uname)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("DISPLAY", "WAYLAND_DISPLAY", "SEK_DESKTOP", "SEK_INSTALL_SPEC")
    }
    env["PATH"] = f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin"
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


def test_macos_installs_desktop_by_default(tmp_path: Path) -> None:
    output = run_install(tmp_path, uname="Darwin")
    assert (
        f"UV:tool install --upgrade --force --python 3.12 "
        f"--with PySide6-Essentials>=6.6 {DEFAULT_SPEC}"
    ) in output
    assert "installed with the desktop interface" in output


def test_headless_linux_skips_desktop_by_default(tmp_path: Path) -> None:
    output = run_install(tmp_path, uname="Linux")
    assert (
        f"UV:tool install --upgrade --force --python 3.12 {DEFAULT_SPEC}"
    ) in output
    assert "--with" not in output
    assert "installed without the desktop interface" in output


def test_graphical_linux_installs_desktop(tmp_path: Path) -> None:
    output = run_install(tmp_path, uname="Linux", extra={"DISPLAY": ":0"})
    assert "--with PySide6-Essentials>=6.6" in output


def test_sek_desktop_zero_skips_desktop(tmp_path: Path) -> None:
    output = run_install(tmp_path, uname="Darwin", extra={"SEK_DESKTOP": "0"})
    assert "--with" not in output
    assert "installed without the desktop interface" in output


def test_sek_desktop_one_forces_desktop(tmp_path: Path) -> None:
    output = run_install(tmp_path, uname="Linux", extra={"SEK_DESKTOP": "1"})
    assert "--with PySide6-Essentials>=6.6" in output
