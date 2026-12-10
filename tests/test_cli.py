from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from conftest import Runner


def test_version(cli: Runner, capsys) -> None:
    assert cli.run("version") == 0
    assert capsys.readouterr().out.strip() == "0.1.0"


def test_unknown_command_exits_one(cli: Runner, capsys) -> None:
    assert cli.run("wat") == 1
    captured = capsys.readouterr()
    assert "Error:" in captured.err
    assert "Traceback" not in captured.err


def test_update_creates_default_config(cli: Runner, remote: Path, monkeypatch) -> None:
    monkeypatch.setenv("SEK_RULES_REPO", str(remote))
    assert cli.run("update") == 0
    config = (cli.home / ".sek" / "config.toml").read_text(encoding="utf-8")
    assert "rules_repo" in config
    assert "rules_ref" in config


def test_invalid_config_key_exits_one(cli: Runner, capsys) -> None:
    directory = cli.home / ".sek"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_text('nope = "x"\n', encoding="utf-8")
    assert cli.run("update") == 1
    assert "nope" in capsys.readouterr().err


def test_python_dash_m_version(cli: Runner) -> None:
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["HOME"] = str(cli.home)
    env["PYTHONPATH"] = str(root / "src")
    completed = subprocess.run(
        [sys.executable, "-m", "sek", "version"],
        cwd=cli.project, env=env, capture_output=True, text=True, check=True,
    )
    assert completed.stdout.strip() == "0.1.0"


def test_invalid_metadata_shape_exits_two(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    (cli.home / ".sek" / "metadata.json").write_text("[]\n", encoding="utf-8")
    assert cli.run("rules", "list") == 2


def test_credentials_are_redacted(cli: Runner, capsys) -> None:
    directory = cli.home / ".sek"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_text(
        'rules_repo = "https://alice:secret@127.0.0.1:1/repo.git"\nrules_ref = "main"\n',
        encoding="utf-8",
    )
    assert cli.run("update") == 1
    combined = capsys.readouterr()
    assert "secret" not in combined.err
    assert "secret" not in combined.out
    assert "alice" not in combined.err
    assert "alice" not in combined.out


def test_invalid_utf8_config_exits_one(cli: Runner, capsys) -> None:
    directory = cli.home / ".sek"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_bytes(b"rules_repo = \xff\n")
    assert cli.run("update") == 1
    assert "Traceback" not in capsys.readouterr().err


def test_invalid_utf8_metadata_exits_two(cli: Runner, remote: Path) -> None:
    cli.config(remote)
    assert cli.run("update") == 0
    (cli.home / ".sek" / "metadata.json").write_bytes(b"\xff")
    assert cli.run("rules", "list") == 2
