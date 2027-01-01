from __future__ import annotations

import errno
import os
import re
import subprocess
import sys
import termios
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install.sh"
DEFAULT_SPEC = "git+https://github.com/ZhangPeibin/sek"


def install_env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        'if [ "$2" = install ] && [ "$UV_FAIL" = 1 ]; then\n'
        "    echo 'uv: install failed' >&2\n"
        "    exit 17\n"
        "fi\n"
        "printf 'UV:%s\\n' \"$*\"\n",
        encoding="utf-8",
    )
    uv.chmod(0o755)
    return {
        "PATH": f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(tmp_path),
        "TERM": "xterm-256color",
        "LANG": "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8",
    }


def run_install(tmp_path: Path, *, extra: dict[str, str] | None = None) -> str:
    env = install_env(tmp_path)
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
    assert "\x1b" not in completed.stdout + completed.stderr
    assert "Shared Engineering Knowledge" not in completed.stdout + completed.stderr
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


def read_terminal(fd: int) -> bytes:
    data = bytearray()
    try:
        while chunk := os.read(fd, 8192):
            data.extend(chunk)
    except OSError as exc:
        if exc.errno != errno.EIO:  # Linux signals EOF with EIO on a PTY.
            raise
    return bytes(data)


def run_piped_install(
    tmp_path: Path,
    *,
    extra: dict[str, str] | None = None,
    columns: int = 80,
    redirect: str = "",
) -> tuple[int, str]:
    master, slave = os.openpty()
    with os.fdopen(master, "rb"), ThreadPoolExecutor(max_workers=1) as reader:
        with os.fdopen(slave, "wb"):
            termios.tcsetwinsize(slave, (24, columns))
            terminal = reader.submit(read_terminal, master)
            result = subprocess.run(
                ["sh"],
                input=SCRIPT.read_bytes(),
                cwd=tmp_path,
                env=install_env(tmp_path) | (extra or {}),
                stdout=subprocess.PIPE if redirect == "stdout" else slave,
                stderr=subprocess.PIPE if redirect == "stderr" else slave,
                timeout=10,
            )
        output = terminal.result() + (result.stdout or b"") + (result.stderr or b"")
    return result.returncode, output.decode()


@pytest.mark.integration
def test_piped_installer_shows_color_logo_in_terminal(tmp_path: Path) -> None:
    code, output = run_piped_install(tmp_path, columns=50)
    assert code == 0, output
    assert re.search(r"\x1b\[[0-9;]+m", output)
    assert "Shared Engineering Knowledge" in output
    assert "/\\_/\\" in output
    assert "SEK is installed" in output


@pytest.mark.integration
def test_terminal_preserves_install_failure(tmp_path: Path) -> None:
    code, output = run_piped_install(tmp_path, extra={"UV_FAIL": "1"})
    assert code == 17
    assert "uv: install failed" in output
    assert "SEK is installed" not in output


@pytest.mark.integration
@pytest.mark.parametrize(
    ("extra", "columns", "redirect"),
    [
        ({"CI": "true"}, 80, ""),
        ({"NO_COLOR": "1"}, 80, ""),
        ({"TERM": "dumb"}, 80, ""),
        ({"LANG": "C"}, 80, ""),
        ({}, 49, ""),
        ({}, 80, "stdout"),
        ({}, 80, "stderr"),
    ],
)
def test_installer_falls_back_to_plain_text(
    tmp_path: Path, extra: dict[str, str], columns: int, redirect: str
) -> None:
    code, output = run_piped_install(tmp_path, extra=extra, columns=columns, redirect=redirect)
    assert code == 0, output
    assert "SEK is installed" in output
    assert "sek update" in output
    assert "\x1b" not in output
    assert "Shared Engineering Knowledge" not in output
    assert "/\\_/\\" not in output
