from __future__ import annotations

import errno
import json
import os
import re
import subprocess
import sys
import termios
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from conftest import Runner, git, write
from sek import __version__

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install.sh"
DEFAULT_SPEC = "git+https://github.com/ZhangPeibin/sek"


def install_env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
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
        "HOME": str(tmp_path / "home"),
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


def _new_shell(cli: Runner, *args: str) -> str:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    env.pop("SEK_VERSION", None)
    env.pop("SEK_INSTALL_SPEC", None)
    result = subprocess.run(
        [sys.executable, "-m", "sek", *args], cwd=cli.project, env=env,
        text=True, capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_release_survives_new_shell_and_unpinned_reinstall_restores_config(
    tmp_path: Path, cli: Runner, remote: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tag = f"v{__version__}"
    source = remote.parent / "source"
    write(source, "pyproject.toml", f'[project]\nversion = "{__version__}"\n')
    git(["add", "."], source)
    git(["commit", "-m", "custom release"], source)
    released = git(["rev-parse", "HEAD"], source)
    git(["tag", "-a", tag, "-m", "release"], source)
    write(source, "rules/team/security.md", "next\n")
    git(["commit", "-am", "next"], source)
    cli.config(source)
    place = cli.home / ".sek"
    original = (place / "config.toml").read_bytes()

    run_install(tmp_path, extra={"SEK_VERSION": tag})
    assert _new_shell(cli, "version") == __version__
    _new_shell(cli, "update")
    metadata = json.loads((place / "metadata.json").read_text())
    assert metadata["source"] == str(source)
    assert metadata["ref"] == tag
    assert metadata["commit"] == released
    _new_shell(cli, "setup", "--team-only")
    _new_shell(cli, "rules", "install", "--team-only")
    _new_shell(cli, "skills", "install")
    for record in (place / "skills.json", cli.project / ".sek/manifest.json"):
        assert json.loads(record.read_text())["commit"] == released

    run_install(tmp_path)
    original_head = git(["rev-parse", "HEAD"], remote)
    git(["fetch", str(source), "main:main"], remote)
    with monkeypatch.context() as override:
        override.setenv("SEK_RULES_REPO", str(remote))
        override.setenv("SEK_RULES_REF", original_head)
        _new_shell(cli, "update")
        assert git(["rev-parse", "HEAD"], place / "cache") == original_head
        assert json.loads((place / "metadata.json").read_text())["source"] == str(remote)
    _new_shell(cli, "update")
    assert git(["rev-parse", "HEAD"], place / "cache") == git(["rev-parse", "HEAD"], source)
    assert (place / "config.toml").read_bytes() == original


@pytest.mark.parametrize("version", [None, "99.99.99", __version__])
def test_release_conflict_preserves_custom_source_and_install(
    tmp_path: Path, cli: Runner, remote: Path, version: str | None, capsys
) -> None:
    source = remote.parent / "source"
    cli.config(source)
    assert cli.run("update") == 0
    assert cli.run("setup", "--team-only") == 0
    place = cli.home / ".sek"
    paths = [
        place / "config.toml", place / "metadata.json", place / "cache/rules/team/security.md",
        cli.project / ".sek/manifest.json", cli.project / ".sek/rules/team/security.md",
    ]
    before = [path.read_bytes() for path in paths]
    tag = f"v{__version__}"
    write(source, "rules/team/security.md", "conflict\n")
    if version:
        write(source, "pyproject.toml", f'[project]\nversion = "{version}"\n')
    git(["add", "."], source)
    git(["commit", "-m", "conflicting release"], source)
    git(["branch" if version == __version__ else "tag", tag], source)
    run_install(tmp_path, extra={"SEK_VERSION": tag})
    assert cli.run("update") == 1
    assert tag in capsys.readouterr().err
    assert [path.read_bytes() for path in paths] == before


def test_update_rejects_pin_incompatible_with_running_cli(
    tmp_path: Path, cli: Runner, remote: Path, capsys
) -> None:
    cli.config(remote)
    run_install(tmp_path, extra={"SEK_VERSION": "v999.0.0"})
    assert cli.run("update") == 1
    assert "CLI" in capsys.readouterr().err
    assert not (cli.home / ".sek/cache").exists()


@pytest.mark.parametrize("value", ["main", "v1.0.0\nmain"])
def test_invalid_release_does_not_replace_existing_pin(tmp_path: Path, value: str) -> None:
    tag = f"v{__version__}"
    run_install(tmp_path, extra={"SEK_VERSION": tag})
    env = dict(os.environ, HOME=str(tmp_path / "home"), SEK_VERSION=value,
               PATH=f"{tmp_path / 'bin'}:/usr/bin:/bin")
    env.pop("SEK_INSTALL_SPEC", None)
    result = subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True)
    assert result.returncode == 1
    assert "SEK_VERSION" in result.stderr
    assert (tmp_path / "home/.sek/release").read_text().strip() == tag


@pytest.mark.parametrize("same_named_branch", [False, True])
def test_pin_blocks_stale_cache_before_changing_installations(
    tmp_path: Path, cli: Runner, remote: Path, same_named_branch: bool, capsys
) -> None:
    tag = f"v{__version__}"
    source = remote.parent / "source"
    write(source, "pyproject.toml", f'[project]\nversion = "{__version__}"\n')
    git(["add", "."], source)
    git(["commit", "-m", "old cache"], source)
    if same_named_branch:
        git(["branch", tag], source)
    cli.config(source, ref=tag if same_named_branch else "main")
    assert cli.run("update") == 0
    assert cli.run("setup", "--team-only", "--agent", "codex") == 0

    write(source, "rules/team/security.md", "released rule\n")
    write(source, "skills/plan-it/workflow.yaml", "id: released\n")
    git(["commit", "-am", "release"], source)
    git(["tag", tag], source)
    run_install(tmp_path, extra={"SEK_VERSION": tag})

    def snapshot() -> dict[Path, bytes | Path | None]:
        return {
            path: path.readlink() if path.is_symlink() else path.read_bytes() if path.is_file() else None
            for root in (cli.home, cli.project)
            for path in root.rglob("*")
        }

    before = snapshot()
    commands = [
        ("rules", "install", "--stack", "go"),
        ("skills", "install", "--agent", "cursor"),
        ("setup", "--stack", "go", "--agent", "cursor"),
        ("skills", "reinstall", "--force", "--agent", "cursor"),
    ]
    for command in commands:
        assert cli.run(*command) == 2
        error = capsys.readouterr().err
        assert tag in error and "sek update" in error
        assert snapshot() == before

    assert cli.run("update") == 0
    for command in commands:
        assert cli.run(*command) == 0
    assert (cli.project / ".sek/rules/team/security.md").read_text() == "released rule\n"
    assert (cli.home / ".agents/skills/plan-it/workflow.yaml").read_text() == "id: released\n"


def test_pin_rejects_cache_checked_out_to_another_commit(
    tmp_path: Path, cli: Runner, remote: Path, capsys
) -> None:
    tag = f"v{__version__}"
    source = remote.parent / "source"
    write(source, "pyproject.toml", f'[project]\nversion = "{__version__}"\n')
    git(["add", "."], source)
    git(["commit", "-m", "release"], source)
    git(["tag", tag], source)
    cli.config(source)
    run_install(tmp_path, extra={"SEK_VERSION": tag})
    assert cli.run("update") == 0
    git(["checkout", "HEAD~1"], cli.home / ".sek/cache")

    assert cli.run("setup", "--team-only") == 2
    assert "sek update" in capsys.readouterr().err
    assert not (cli.home / ".agents").exists()
    assert not (cli.project / ".sek").exists()
