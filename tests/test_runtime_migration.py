import json
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = Path(__file__).parent / "fixtures/observations/state-v1.sql"


def populate(root):
    root.mkdir(mode=0o700)
    db = root / "state.db"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(SCHEMA.read_text())
        conn.execute("INSERT INTO session_metadata(provider,native_session_id,alias) VALUES(?,?,?)",
                     ("claude", "session-1", "private alias"))
        conn.commit()
    db.chmod(0o600)
    return db


def test_inspect_is_read_only(cli, tmp_path, capsys):
    root = tmp_path / "snapshot"
    db = populate(root)
    before = db.read_bytes()
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 0
    report = json.loads(capsys.readouterr().out)
    assert len(report["counts"]) == 9
    assert report["counts"]["session_metadata"] == 1
    assert "private alias" not in str(report)
    assert list(root.iterdir()) == [db] and db.read_bytes() == before
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA user_version=2")
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 1


def test_inspect_refuses_unstable_or_legacy_sources(cli, tmp_path):
    root = tmp_path / "snapshot"
    db = populate(root)
    for name in ("state.db-wal", "tasks.db", "session-labels.json"):
        path = root / name
        path.touch()
        assert cli.run("runtime", "migrate", "inspect", str(root)) == 1
        path.unlink()
    db.chmod(0o644)
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 1
    db.unlink()
    old = root / "tasks.db"
    old.touch()
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 1
    assert list(root.iterdir()) == [old]


def test_artifact_privacy_and_ownership(cli, tmp_path, capsys):
    from sek.runtime.artifact import HEADINGS

    root = tmp_path / "snapshot"
    db = populate(root)
    artifacts = root / "handoff-artifacts"
    artifacts.mkdir(mode=0o700)
    folder = artifacts / "task-x"
    folder.mkdir(mode=0o700)
    file = folder / "handoff.md"
    file.write_text("\n".join(h + "\nprivate note" for h in HEADINGS))
    file.chmod(0o600)
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 1
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""INSERT INTO operation_tasks
            (task_id, state, source_provider, source_session_id, source_record_path,
             source_working_directory, created_at_ms, state_changed_at_ms, artifact_path,
             plan_artifact_path) VALUES ('task-x','ready','claude','s','a','b',1,1,?,?)""",
                     (str(file), str(file)))
        conn.commit()
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 0
    with closing(sqlite3.connect(db)) as conn:
        args = ["--add-dir", str(folder),
                f"Read the Handoff Artifact at {file} and continue the work in this new Claude Code Session."]
        conn.execute("UPDATE operation_tasks SET plan_arguments_json=?", (json.dumps(args),))
        conn.commit()
    archive = tmp_path / "archive"
    archive.mkdir(mode=0o700)
    assert cli.run("runtime", "migrate", "stage", str(root), str(archive), "a", "--confirm") == 0
    moved = archive.rename(tmp_path / "moved")
    assert cli.run("runtime", "migrate", "verify", str(moved), "a") == 1
    before = db.read_bytes()
    for _ in range(2):
        assert cli.run("runtime", "migrate", "rehearse", str(root)) == 0
        assert db.read_bytes() == before
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("UPDATE operation_tasks SET plan_arguments_json='[]'")
        conn.commit()
    assert cli.run("runtime", "migrate", "rehearse", str(root)) == 1
    file.write_text(file.read_text() + "\n### Transcript\nprivate note")
    assert cli.run("runtime", "migrate", "inspect", str(root)) == 1
    captured = capsys.readouterr()
    assert "private note" not in captured.out + captured.err


def test_versioned_archive(cli, tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "archive"
    target.mkdir(mode=0o700)
    db = populate(source)
    original = db.read_bytes()
    prefix = ("runtime", "migrate")
    assert cli.run(*prefix, "stage", str(source), str(target), "a") == 1
    for key in ("a", "a", "b"):
        assert cli.run(*prefix, "stage", str(source), str(target), key, "--confirm") == 0
        assert cli.run(*prefix, "verify", str(target), key) == 0
        assert cli.run(*prefix, "activate", str(target), key, "--confirm") == 0
    pointer = target / "active.json"
    assert json.loads(pointer.read_bytes())["active"] == "b"
    (target / "version-b/state.db").write_bytes(b"corrupt")
    assert cli.run(*prefix, "rollback", str(target), "b", "--confirm") == 0
    assert json.loads(pointer.read_bytes())["active"] == "a"
    (target / "version-b/state.db").write_bytes(b"corrupt")
    assert cli.run(*prefix, "activate", str(target), "b", "--confirm") == 1
    assert json.loads(pointer.read_bytes())["active"] == "a"
    assert db.read_bytes() == original
