"""Stage and verify immutable historical snapshots, isolated from live control."""
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from ..errors import SekError
from .managed import _publish
from .migration import _private, _snapshot, _verify_artifacts, inspect
from .rehearsal import _copy, _relocate, _valid_schema


def _version(root, key):
    _private(root, directory=True)
    if root.resolve() != root or not re.fullmatch("[A-Za-z0-9_-]{1,64}", key):
        raise SekError(1, "Invalid archive root or migration ID.")
    return root / ("version-" + key)


def _digest(root):
    digest = hashlib.sha256()
    for entry in sorted(root.rglob("*")):
        if entry == root / "manifest.json":
            continue
        if entry.is_dir():
            _private(entry, directory=True)
            continue
        _private(entry)
        digest.update(os.fsencode(entry.relative_to(root)) + b"\0")
        with entry.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def verify(root, key):
    version = _version(root, key)
    _private(version, directory=True)
    manifest = version / "manifest.json"
    _private(manifest)
    try:
        saved = json.loads(manifest.read_bytes())
        if saved["id"] != key or saved["digest"] != _digest(version):
            raise SekError(1, "Staged data has changed.")
        report = inspect(version)
        uri = (version / "state.db").as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            for task, path in conn.execute(
                "SELECT task_id, artifact_path FROM operation_tasks WHERE state='ready'"
            ):
                if path != str(version / "handoff-artifacts" / task / "handoff.md"):
                    raise SekError(1, "Archive moved. Restage from the offline source.")
        if report != saved["report"]:
            raise SekError(1, "Staged metadata differs.")
        return report
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise SekError(1, "Invalid archive manifest.") from exc


def stage(source: Path, root: Path, key: str):
    source = source.absolute()
    if source.is_relative_to(root) or root.is_relative_to(source):
        raise SekError(1, "Source and archive roots must be separate.")
    target = _version(root, key)
    report = inspect(source)
    if report["tasks_requiring_review"] or any(report["counts"][name] for name in (
            "managed_current_runs", "managed_metadata_syncs", "managed_resume_registrations",
            "managed_launch_registrations")):
        raise SekError(1, "Reconcile outstanding operations before staging.")
    before = _snapshot(source)
    signature = _digest(source)
    if target.exists():
        verified = verify(root, key)
        if json.loads((target / "manifest.json").read_bytes())["source"] != signature:
            raise SekError(1, "Migration ID already used with another source.")
        return verified
    target.mkdir(mode=0o700)
    db = target / "state.db"
    try:
        _copy(source / "state.db", db)
        if not _valid_schema(db):
            raise SekError(1, "Unexpected database objects.")
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("PRAGMA foreign_keys=ON")
            _verify_artifacts(source, conn)
            with conn:
                _relocate(conn, source, target)
        if (_snapshot(source).st_ctime_ns != before.st_ctime_ns or _digest(source) != signature
                or inspect(target) != report):
            raise SekError(1, "Source changed or archive mismatch.")
        _publish(target / "manifest.json", dict(id=key, source=signature, report=report,
                                               digest=_digest(target)), create=True)
        return verify(root, key)
    except (ValueError, sqlite3.Error, RecursionError) as exc:
        raise SekError(1, "Incomplete archive isolated. Use a new ID after review.") from exc


def switch(root, key, *, rollback=False):
    """Publish only an archive pointer. Never grant authority over imported runs."""
    import fcntl

    _version(root, key)
    pointer = root / "active.json"
    with os.fdopen(os.open(root / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = prior = None
        if pointer.exists():
            _private(pointer)
            try:
                state = json.loads(pointer.read_bytes())
                active, prior = state["active"], state["previous"]
            except (ValueError, KeyError, TypeError, RecursionError) as exc:
                raise SekError(1, "Invalid archive pointer.") from exc
        for value in (active, prior):
            if value is not None and (not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}", value)):
                raise SekError(1, "Invalid archive pointer.")
        if rollback and active != key:
            raise SekError(1, "Rollback must name the active version.")
        target = prior if rollback else key
        if target:
            verify(root, target)
        if active != target:
            _publish(pointer, {"active": target, "previous": active})
            fd = os.open(root, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        return {"active": target, "mode": "archive-only"}
