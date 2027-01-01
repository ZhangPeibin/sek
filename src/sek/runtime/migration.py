"""Offline preflight. No initialization, recovery, writes or control."""
import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

from ..errors import SekError

TABLES = (
    "operation_tasks", "managed_launch_registrations", "binding_receipts",
    "managed_sessions", "managed_current_runs", "managed_resume_registrations",
    "managed_metadata_syncs", "managed_launch_title_associations", "session_metadata",
)


def _private(path: Path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    mode = 0o700 if directory else 0o600
    if (not kind(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != mode or (not directory and info.st_nlink != 1)):
        raise SekError(1, "Snapshot ownership, type or permissions are unsafe.")
    return info


def _snapshot(root):
    _private(root, directory=True)
    if root.resolve() != root:
        raise SekError(1, "Use the physical snapshot directory.")
    for item in root.iterdir():
        if item.name.startswith(("state.db-", "tasks.db", "managed-launches.db", "session-labels.json")):
            raise SekError(1, "Legacy state or SQLite sidecars require offline reconciliation.")
    return _private(root / "state.db")


def inspect(source: Path) -> dict:
    root = source.absolute()
    try:
        before = _snapshot(root)
        uri = (root / "state.db").as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            if conn.execute("PRAGMA user_version").fetchone() != (1,):
                raise SekError(1, "Unsupported state schema.")
            tables = {name for name, in conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )}
            if tables != set(TABLES):
                raise SekError(1, "Unexpected state tables.")
            if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise SekError(1, "State integrity check failed.")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise SekError(1, "Broken state references.")
            counts = {name: conn.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
                      for name in TABLES}
            pending = conn.execute(
                "SELECT count(*) FROM operation_tasks WHERE state NOT IN "
                "('ready','failed','cancelled') OR deletion_requested_at_ms IS NOT NULL"
            ).fetchone()[0]
            artifacts = _verify_artifacts(root, conn)
        after = _snapshot(root)
        if (before.st_ino, before.st_ctime_ns) != (after.st_ino, after.st_ctime_ns):
            raise SekError(1, "Snapshot changed during inspection.")
    except (OSError, sqlite3.Error) as exc:
        raise SekError(1, "Cannot inspect a stable, private state.db snapshot.") from exc
    return {"schema": 1, "counts": counts, "tasks_requiring_review": pending,
            "artifacts_checked": artifacts, "mode": "inspection-only"}


def _verify_artifacts(root, conn):
    from .artifact import validate

    folder = root / "handoff-artifacts"
    expected = set()
    original = None
    for task, state, path, plan in conn.execute(
        "SELECT task_id, state, artifact_path, plan_artifact_path FROM operation_tasks"
    ):
        if state != "ready" and path is None and plan is None:
            continue
        if (not isinstance(task, str) or not task or task in (".", "..")
                or "/" in task or "\x00" in task or state != "ready"):
            raise SekError(1, "Invalid task ownership.")
        file = folder / task / "handoff.md"
        # Stored absolute paths are evidence only. Read solely within the offline copy.
        relative = Path("handoff-artifacts") / task / "handoff.md"
        if not isinstance(path, str) or not Path(path).is_absolute() or ".." in Path(path).parts:
            raise SekError(1, "Unsafe handoff reference.")
        origin = Path(path).parents[2] if len(Path(path).parents) >= 3 else None
        if origin is None or original not in (None, origin) or path != str(origin / relative) or plan != path:
            raise SekError(1, "Handoff reference requires manual reconciliation.")
        original = origin
        _private(folder, directory=True)
        _private(file.parent, directory=True)
        if set(file.parent.iterdir()) != {file}:
            raise SekError(1, "Unexpected handoff files.")
        _private(file)
        validate(file.read_bytes())
        expected.add(file.parent)
    if folder.exists() or folder.is_symlink():
        _private(folder, directory=True)
        if set(folder.iterdir()) != expected:
            raise SekError(1, "Unreferenced handoff directory.")
    return len(expected)
