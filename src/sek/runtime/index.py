"""Disposable observation metadata only. Never open Mudi's state database."""
import json
import logging
import os
import sqlite3
import stat
import tempfile
from contextlib import closing
from pathlib import Path

LOG = logging.getLogger(__name__)


def private_root(home: Path) -> Path:
    folder = home
    for name in ("Library", "Application Support", "sek", "runtime"):
        folder /= name
        folder.mkdir(mode=0o700, exist_ok=True)
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
            raise PermissionError("unsafe index directory")
    if info.st_mode & 0o077:
        raise PermissionError("shared index directory")
    return folder


def _location(home: Path) -> Path:
    db = private_root(home) / "index.db"
    try:
        info = db.lstat()
    except FileNotFoundError:
        return db
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or info.st_mode & 0o077):
        raise PermissionError("unsafe index")
    return db


def load(home: Path) -> dict:
    try:
        db = _location(home)
        if not db.exists():
            return {}
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            return {Path(os.fsdecode(path)): json.loads(data)
                    for path, data in conn.execute("SELECT path, data FROM sessions_v1")}
    except (OSError, sqlite3.Error, TypeError, ValueError, RecursionError):
        LOG.warning("Ignoring unavailable session cache")
        return {}


def publish(home: Path, records) -> None:
    try:
        db = _location(home)
        fd, temp = tempfile.mkstemp(dir=db.parent)
        try:
            os.close(fd)
            with closing(sqlite3.connect(temp)) as conn:
                conn.execute("CREATE TABLE sessions_v1(path BLOB PRIMARY KEY, data TEXT)")
                conn.executemany("INSERT INTO sessions_v1 VALUES (?, ?)", records)
                conn.commit()
            os.replace(temp, db)
        finally:
            Path(temp).unlink(missing_ok=True)
    except (OSError, sqlite3.Error):
        LOG.warning("Session cache unavailable; using in-memory observations")
