"""Rehearse snapshot relocation inside a private, disposable directory."""
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from ..errors import SekError
from .migration import inspect, _snapshot, _verify_artifacts


def _arguments(path, provider):
    return ["--add-dir", str(path.parent),
            f"Read the Handoff Artifact at {path} and continue the work in this new {provider} Session."]


def _relocate(conn, source, target):
    for task, raw, stored in conn.execute(
        "SELECT task_id,plan_arguments_json,artifact_path FROM operation_tasks WHERE state='ready'"
    ).fetchall():
        if not isinstance(task, str) or not task or task in (".", "..") or "/" in task:
            raise SekError(1, "Invalid task identifier.")
        relative = Path("handoff-artifacts") / task / "handoff.md"
        old, new = source / relative, target / relative
        updated = None
        if raw is not None:
            args = json.loads(raw)
            for provider in ("Claude Code", "Codex CLI"):
                if args == _arguments(Path(stored), provider):
                    updated = json.dumps(_arguments(new, provider))
                    break
            else:
                raise SekError(1, "Unknown launch plan, reconciliation required.")
        new.parent.parent.mkdir(mode=0o700, exist_ok=True)
        new.parent.mkdir(mode=0o700)
        _copy(old, new)
        conn.execute(
            "UPDATE operation_tasks SET artifact_path=?, plan_artifact_path=?, "
            "plan_arguments_json=? WHERE task_id=?", (str(new), str(new), updated, task)
        )


def _copy(source, target):
    import shutil
    import filecmp

    with source.open("rb") as src, os.fdopen(
        os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as dst:
        shutil.copyfileobj(src, dst)
        dst.flush()
        os.fsync(dst.fileno())
    if not filecmp.cmp(source, target, shallow=False):
        raise SekError(1, "Snapshot copy mismatch.")


def rehearse(source: Path) -> dict:
    source = source.absolute()
    report = inspect(source)
    if report["tasks_requiring_review"] or any(
        report["counts"][table] for table in (
            "managed_current_runs", "managed_metadata_syncs", "managed_resume_registrations",
            "managed_launch_registrations",
        )
    ):
        raise SekError(1, "Pending or managed state requires reconciliation.")
    try:
        before = _snapshot(source)
        with tempfile.TemporaryDirectory(prefix="sek-rehearse-") as scratch:
            target = Path(scratch).resolve()
            db = target / "state.db"
            _copy(source / "state.db", db)
            if not _valid_schema(db):
                raise SekError(1, "Unexpected database objects.")
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("PRAGMA trusted_schema=OFF")
                conn.execute("PRAGMA foreign_keys=ON")
                _verify_artifacts(source, conn)
                with conn:
                    _relocate(conn, source, target)
            if inspect(target) != report:
                raise SekError(1, "Rehearsal counts differ.")
            after = _snapshot(source)
            if (before.st_ino, before.st_ctime_ns) != (after.st_ino, after.st_ctime_ns):
                raise SekError(1, "Source changed during rehearsal.")
    except (OSError, sqlite3.Error, ValueError, RecursionError) as exc:
        raise SekError(1, "Offline rehearsal failed.") from exc
    return {**report, "mode": "rehearsal-only"}


def _valid_schema(db):
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        return not conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type NOT IN ('table','index') "
            "OR upper(sql) LIKE 'CREATE VIRTUAL%'"
        ).fetchone()
